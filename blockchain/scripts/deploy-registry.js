const hre = require("hardhat");

async function main() {
  const OBadgeNSRegistry = await hre.ethers.getContractFactory("OBadgeNSRegistry");
  const registry = await OBadgeNSRegistry.deploy();

  await registry.waitForDeployment();

  const address = await registry.getAddress();
  const network = await hre.ethers.provider.getNetwork();

  console.log(`OBadgeNSRegistry deployed: ${address}`);
  console.log(`network: ${hre.network.name}`);
  console.log(`chainId: ${network.chainId.toString()}`);
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});