import { ethers, network } from "hardhat";
import * as fs from "fs"; import * as path from "path";

export async function deployAll(arbiter?: string) {
  const [deployer] = await ethers.getSigners();
  const reg = await (await ethers.getContractFactory("CoalitionRegistry")).deploy(); await reg.waitForDeployment();
  const rep = await (await ethers.getContractFactory("ReputationRegistry")).deploy(); await rep.waitForDeployment();
  const aud = await (await ethers.getContractFactory("DecisionAuditRegistry")).deploy(); await aud.waitForDeployment();
  const esc = await (await ethers.getContractFactory("ProcurementEscrow")).deploy(
    await reg.getAddress(), await rep.getAddress(), await aud.getAddress(), arbiter ?? deployer.address);
  await esc.waitForDeployment();
  await (await rep.setRecorder(await esc.getAddress(), true)).wait();     // only escrow may write reputation
  await (await aud.setRecorder(await esc.getAddress(), true)).wait();
  return { reg, rep, aud, esc, deployer };
}

async function main() {
  const { reg, rep, aud, esc, deployer } = await deployAll();
  const out = { network: network.name, chainId: Number((await ethers.provider.getNetwork()).chainId), deployer: deployer.address,
    CoalitionRegistry: await reg.getAddress(), ReputationRegistry: await rep.getAddress(),
    DecisionAuditRegistry: await aud.getAddress(), ProcurementEscrow: await esc.getAddress() };
  fs.mkdirSync(path.join(__dirname, "../deployments"), { recursive: true });
  fs.writeFileSync(path.join(__dirname, `../deployments/${network.name}.json`), JSON.stringify(out, null, 2));
  console.log(out);
}
if (require.main === module) main().catch((e) => { console.error(e); process.exit(1); });
