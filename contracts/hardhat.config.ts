import { HardhatUserConfig } from "hardhat/config";
import "@nomicfoundation/hardhat-toolbox";
import * as dotenv from "dotenv"; dotenv.config({ path: "../.env" });

// Hedera Testnet via the JSON-RPC relay (chainId 296). Needs a funded ECDSA testnet account (portal.hedera.com).
const keys = [process.env.COORDINATOR_KEY, process.env.MEMBER_KEY_GREENPACK, process.env.MEMBER_KEY_URBANCART, process.env.MEMBER_KEY_FRESHBOX,
              process.env.SUPPLIER_KEY, process.env.VERIFIER_KEY].filter((k): k is string => !!k);
const config: HardhatUserConfig = {
  solidity: { version: "0.8.24", settings: { optimizer: { enabled: true, runs: 200 }, viaIR: true } },
  networks: {
    hederaTestnet: { url: process.env.HEDERA_RPC_URL || "https://testnet.hashio.io/api", chainId: 296, accounts: keys },
    localhost: { url: "http://127.0.0.1:8545" },
  },
};
export default config;
