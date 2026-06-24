const hre = require("hardhat");

async function main() {
  const OBadgeNSAnchor = await hre.ethers.getContractFactory("OBadgeNSAnchor");
  const anchor = await OBadgeNSAnchor.deploy();

  await anchor.waitForDeployment();

  const address = await anchor.getAddress();
  console.log(`OBadgeNSAnchor deploye: ${address}`);
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});