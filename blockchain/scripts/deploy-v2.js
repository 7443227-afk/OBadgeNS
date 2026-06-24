const hre = require("hardhat");

async function main() {
  const OBadgeNSAnchorV2 = await hre.ethers.getContractFactory("OBadgeNSAnchorV2");
  const anchor = await OBadgeNSAnchorV2.deploy();

  await anchor.waitForDeployment();

  const address = await anchor.getAddress();
  console.log(`OBadgeNSAnchorV2 deploye: ${address}`);
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});