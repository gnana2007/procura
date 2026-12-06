/** Real contract lifecycle: create coalition -> 3 member approvals -> escrow -> 3 funds -> evidence -> confirms -> release.
 *  Runs on in-process Hardhat (`npm run e2e:local`) or Hedera Testnet (`npm run e2e:hedera`, needs funded keys in ../.env).
 *  Prints real tx hashes/receipts; any revert aborts the script (nothing is faked). */
import { ethers, network } from "hardhat";
import { deployAll } from "./deploy";

const cents = (c: number) => BigInt(c) * 10n ** 13n;            // same scaling as backend WEI_PER_CENT
async function step(label: string, p: Promise<any>) {
  const tx = await p; const r = await tx.wait();
  console.log(`✔ ${label.padEnd(34)} tx=${tx.hash} block=${r.blockNumber} gas=${r.gasUsed}`); return r;
}
async function main() {
  const signers = await ethers.getSigners();
  if (signers.length < 6) throw new Error("need 6 signers: coordinator, 3 members, supplier, verifier (set keys in ../.env for testnet)");
  const [coord, a, b, c, supplier, verifier] = signers;
  const { reg, esc, rep, aud } = await deployAll(coord.address);
  console.log("network:", network.name, "| escrow:", await esc.getAddress());
  const id = ethers.id("demo-coalition-" + Date.now()), ah = ethers.id("agreement-hash-from-backend");
  const amounts = [143775, 119151, 82782].map(cents), members = [a, b, c];
  await step("createCoalition", reg.createCoalition(id, members.map(m => m.address), ah));
  for (const [i, m] of members.entries()) await step(`approve[member ${i}]`, reg.connect(m).approve(id, ah));
  const latest = (await ethers.provider.getBlock("latest"))!.timestamp;
  await step("createEscrow", esc.createEscrow(id, supplier.address, verifier.address, latest + 86400, 30, members.map(m => m.address), amounts));
  for (const [i, m] of members.entries()) await step(`fund[member ${i}]`, esc.connect(m).fund(id, { value: amounts[i] }));
  await step("submitDeliveryEvidence", esc.connect(verifier).submitDeliveryEvidence(id, ethers.id("delivery-note")));
  for (const [i, m] of members.entries()) await step(`confirmReceipt[member ${i}]`, esc.connect(m).confirmReceipt(id));
  await step("release", esc.release(id));
  console.log("supplier reputation:", await rep.reputation(supplier.address));
  console.log("audit entries:", (await aud.count(id)).toString());
}
main().catch((e) => { console.error(e); process.exit(1); });
