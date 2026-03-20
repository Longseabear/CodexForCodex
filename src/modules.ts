import type { AgentTask, ModuleAgent, ModuleDescriptor } from "./contracts.js";

function createModuleAgent(descriptor: ModuleDescriptor): ModuleAgent {
  return {
    descriptor,
    analyzeTask(task: AgentTask) {
      const matchedHints = (task.fileHints ?? []).filter((hint) =>
        descriptor.ownedDirectories.some((dir) => hint.startsWith(dir)),
      );

      return {
        summary: `${descriptor.name} owns the most relevant boundary for this task.`,
        relevantFiles: matchedHints.length > 0 ? matchedHints : descriptor.sensitiveFiles,
        localReasoning: [
          `${descriptor.name} is responsible for ${descriptor.purpose}.`,
          `Public interfaces: ${descriptor.publicInterfaces.join(", ") || "none declared yet"}.`,
          `Key invariants: ${descriptor.invariants.join(", ") || "none declared yet"}.`,
        ].join(" "),
        dependencies: descriptor.dependencies,
        risks: [
          "Cross-module contracts should be confirmed before interface changes.",
          "Ownership metadata is currently static and should be kept aligned with the repo layout.",
        ],
        recommendedValidation: [
          ...descriptor.buildCommands,
          ...descriptor.testCommands,
        ],
        escalationNotes:
          descriptor.dependencies.length > 0
            ? `If this changes shared behavior, confirm with: ${descriptor.dependencies.join(", ")}.`
            : "No mandatory cross-module confirmation identified from local metadata.",
      };
    },
  };
}

export const moduleRegistry: Record<string, ModuleAgent> = {
  orchestrator: createModuleAgent({
    name: "orchestrator",
    ownedDirectories: ["src/orchestrator.ts", "src/index.ts"],
    purpose: "task classification, routing, and result aggregation",
    publicInterfaces: ["orchestrateTask", "inferOwners", "classifyTask"],
    invariants: [
      "does not route all tasks to all modules",
      "uses ownership metadata before broadening scope",
    ],
    testCommands: ["npm run check"],
    buildCommands: ["npm run build"],
    dependencies: ["gateway", "registry"],
    sensitiveFiles: ["src/orchestrator.ts"],
  }),
  gateway: createModuleAgent({
    name: "gateway",
    ownedDirectories: ["src/contracts.ts"],
    purpose: "shared MCP-style contracts and agent communication payloads",
    publicInterfaces: ["McpRequest", "ModuleAnalysis", "OrchestrationResult"],
    invariants: [
      "payloads stay structured and compact",
      "cross-module requests remain explicit",
    ],
    testCommands: ["npm run check"],
    buildCommands: ["npm run build"],
    dependencies: [],
    sensitiveFiles: ["src/contracts.ts"],
  }),
  registry: createModuleAgent({
    name: "registry",
    ownedDirectories: ["src/modules.ts"],
    purpose: "module ownership metadata and local specialist summaries",
    publicInterfaces: ["moduleRegistry"],
    invariants: [
      "each module owns a bounded directory set",
      "module facts are concise and reusable",
    ],
    testCommands: ["npm run check"],
    buildCommands: ["npm run build"],
    dependencies: ["orchestrator"],
    sensitiveFiles: ["src/modules.ts"],
  }),
};

export function listModules(): ModuleDescriptor[] {
  return Object.values(moduleRegistry).map((agent) => agent.descriptor);
}
