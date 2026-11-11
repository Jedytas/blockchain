const fs = require("node:fs");
const path = require("node:path");
const solc = require("solc");

const source = fs.readFileSync(path.join(__dirname, "SampleRegistry.sol"), "utf8");
const input = {
  language: "Solidity",
  sources: { "SampleRegistry.sol": { content: source } },
  settings: {
    evmVersion: "shanghai",
    outputSelection: { "*": { "*": ["abi", "evm.bytecode.object", "evm.deployedBytecode.object"] } }
  }
};
const result = JSON.parse(solc.compile(JSON.stringify(input)));
for (const error of result.errors || []) console.error(error.formattedMessage);
if (result.errors?.some(error => error.severity === "error")) process.exit(1);

const registry = result.contracts["SampleRegistry.sol"].SampleRegistry;
const build = path.join(__dirname, "build");
fs.mkdirSync(build, { recursive: true });
fs.writeFileSync(path.join(build, "registry.json"), JSON.stringify({
  abi: registry.abi,
  bytecode: registry.evm.bytecode.object,
  runtime: registry.evm.deployedBytecode.object
}));
