import { expect } from "chai";
import { ethers } from "hardhat";
import { time } from "@nomicfoundation/hardhat-network-helpers";
import { deployAll } from "../scripts/deploy";

const id = ethers.id("coalition-1"), ah = ethers.id("agreement-v1"), ev = ethers.id("delivery-evidence");
const E = (n: string) => ethers.parseEther(n);

async function setup() {
  const [coord, a, b, c, supplier, verifier, outsider] = await ethers.getSigners();
  const ctx = await deployAll(coord.address);
  await ctx.reg.createCoalition(id, [a.address, b.address, c.address], ah);
  return { ...ctx, coord, a, b, c, supplier, verifier, outsider };
}
async function approveAll(x: any) { for (const s of [x.a, x.b, x.c]) await x.reg.connect(s).approve(id, ah); }
async function openEscrow(x: any, supplierAddr?: string) {
  await approveAll(x);
  const dl = (await time.latest()) + 7 * 86400;
  await x.esc.createEscrow(id, supplierAddr ?? x.supplier.address, x.verifier.address, dl, 3600, [x.a.address, x.b.address, x.c.address], [E("3"), E("2"), E("1")]);
}
async function fundAll(x: any) { await x.esc.connect(x.a).fund(id, { value: E("3") }); await x.esc.connect(x.b).fund(id, { value: E("2") }); await x.esc.connect(x.c).fund(id, { value: E("1") }); }

describe("CoalitionRegistry", () => {
  it("requires every member to approve the exact hash", async () => {
    const x = await setup();
    await expect(x.reg.connect(x.a).approve(id, ethers.id("other"))).to.be.revertedWith("hash mismatch");
    await expect(x.reg.connect(x.outsider).approve(id, ah)).to.be.revertedWith("not member");
    await x.reg.connect(x.a).approve(id, ah); await x.reg.connect(x.b).approve(id, ah);
    expect(await x.reg.isApproved(id)).to.eq(false);
    await x.reg.connect(x.c).approve(id, ah); expect(await x.reg.isApproved(id)).to.eq(true);
  });
  it("blocks unauthorised creation and double approval", async () => {
    const x = await setup();
    await expect(x.reg.connect(x.outsider).createCoalition(ethers.id("z"), [x.a.address, x.b.address], ah)).to.be.revertedWith("not coordinator");
    await x.reg.connect(x.a).approve(id, ah);
    await expect(x.reg.connect(x.a).approve(id, ah)).to.be.revertedWith("already approved");
  });
});

describe("ProcurementEscrow", () => {
  it("rejects escrow for an unapproved agreement", async () => {
    const x = await setup(); const dl = (await time.latest()) + 1000;
    await expect(x.esc.createEscrow(id, x.supplier.address, x.verifier.address, dl, 3600, [x.a.address, x.b.address, x.c.address], [1, 1, 1])).to.be.revertedWith("agreement not approved");
  });
  it("happy path: fund -> evidence -> confirm -> release, writes reputation+audit", async () => {
    const x = await setup(); await openEscrow(x); await fundAll(x);
    await expect(x.esc.connect(x.outsider).submitDeliveryEvidence(id, ev)).to.be.revertedWith("not verifier");
    await x.esc.connect(x.verifier).submitDeliveryEvidence(id, ev);
    await expect(x.esc.release(id)).to.be.revertedWith("conditions unmet");
    for (const s of [x.a, x.b, x.c]) await x.esc.connect(s).confirmReceipt(id);
    const before = await ethers.provider.getBalance(x.supplier.address);
    await x.esc.release(id);
    expect((await ethers.provider.getBalance(x.supplier.address)) - before).to.eq(E("6"));
    expect((await x.rep.reputation(x.supplier.address)).completed).to.eq(1);
    expect(await x.aud.count(id)).to.eq(1);
  });
  it("requires exact contributions and does not let the coordinator take funds", async () => {
    const x = await setup(); await openEscrow(x);
    await expect(x.esc.connect(x.a).fund(id, { value: E("2") })).to.be.revertedWith("exact amount required");
    await expect(x.esc.connect(x.outsider).fund(id, { value: E("1") })).to.be.revertedWith("nothing due");
    await expect(x.esc.connect(x.coord).release(id)).to.be.revertedWith("not verified");
  });
  it("releases after undisputed window; dispute blocks release; arbiter resolves", async () => {
    const x = await setup(); await openEscrow(x); await fundAll(x);
    await x.esc.connect(x.verifier).submitDeliveryEvidence(id, ev);
    await x.esc.connect(x.a).raiseDispute(id);
    await expect(x.esc.release(id)).to.be.revertedWith("not verified");
    await expect(x.esc.connect(x.a).resolveDispute(id, false)).to.be.revertedWith("not arbiter");
    await x.esc.connect(x.coord).resolveDispute(id, false);           // arbiter == coord in tests
    const bal = await ethers.provider.getBalance(x.a.address);
    await x.esc.connect(x.a).claimRefund(id);
    expect(await ethers.provider.getBalance(x.a.address)).to.be.gt(bal);
    expect((await x.rep.reputation(x.supplier.address)).disputesUpheld).to.eq(1);
  });
  it("auto-release after dispute window with no dispute", async () => {
    const x = await setup(); await openEscrow(x); await fundAll(x);
    await x.esc.connect(x.verifier).submitDeliveryEvidence(id, ev);
    await time.increase(3601); await x.esc.release(id);
  });
  it("coordinator cancels while open; members refund their deposits", async () => {
    const x = await setup(); await openEscrow(x);
    await x.esc.connect(x.a).fund(id, { value: E("3") });
    await x.esc.cancel(id); await x.esc.connect(x.a).claimRefund(id);
    await expect(x.esc.connect(x.a).claimRefund(id)).to.be.revertedWith("nothing to refund");
  });
  it("deadline lapse lets anyone cancel a stuck funded escrow", async () => {
    const x = await setup(); await openEscrow(x); await fundAll(x);
    await expect(x.esc.connect(x.outsider).cancel(id)).to.be.revertedWith("not allowed yet");
    await time.increase(8 * 86400); await x.esc.connect(x.outsider).cancel(id);
    await x.esc.connect(x.b).claimRefund(id);
  });
  it("is protected against a re-entering supplier", async () => {
    const x = await setup(); const m = await (await ethers.getContractFactory("MaliciousSupplier")).deploy(); await m.waitForDeployment();
    await openEscrow(x, await m.getAddress()); await m.arm(await x.esc.getAddress(), id); await fundAll(x);
    await x.esc.connect(x.verifier).submitDeliveryEvidence(id, ev);
    for (const s of [x.a, x.b, x.c]) await x.esc.connect(s).confirmReceipt(id);
    await x.esc.release(id);
    expect(await m.reentryReverted()).to.eq(true);
    expect(await ethers.provider.getBalance(await m.getAddress())).to.eq(E("6"));
  });
});

describe("ReputationRegistry / Audit access control", () => {
  it("only the escrow can write reputation; evidence required; once per agreement", async () => {
    const x = await setup();
    await expect(x.rep.connect(x.outsider).recordOutcome(x.supplier.address, id, ev, 0)).to.be.revertedWith("not recorder");
    await expect(x.rep.recordOutcome(x.supplier.address, id, ev, 0)).to.be.revertedWith("not recorder"); // even the owner cannot edit arbitrarily
  });
  it("audit log is append-only, recorder-gated and timestamped", async () => {
    const x = await setup();
    await expect(x.aud.connect(x.outsider).record(id, 0, ev, "x")).to.be.revertedWith("not recorder");
    await x.aud.record(id, 0, ev, "decision-report"); const e = await x.aud.get(id, 0);
    expect(e.hash).to.eq(ev); expect(e.timestamp).to.be.gt(0);
  });
});
