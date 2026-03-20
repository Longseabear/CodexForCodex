import { orchestrateTask } from "./orchestrator.js";
import { listModules } from "./modules.js";

const demoTask = {
  title: "Check orchestrator routing for interface change",
  description:
    "We need to validate whether an interface change between orchestrator and registry should be treated as multi-module.",
  fileHints: ["src/orchestrator.ts", "src/modules.ts"],
  requestedModules: ["orchestrator", "registry"],
};

const result = orchestrateTask(demoTask);

console.log("Registered modules:");
for (const moduleInfo of listModules()) {
  console.log(`- ${moduleInfo.name}: ${moduleInfo.purpose}`);
}

console.log("\nOrchestration result:");
console.log(JSON.stringify(result, null, 2));
