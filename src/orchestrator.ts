import type {
  AgentTask,
  ModuleAnalysis,
  OrchestrationResult,
  TaskClassification,
} from "./contracts.js";
import { moduleRegistry } from "./modules.js";

export function classifyTask(task: AgentTask): TaskClassification {
  const text = `${task.title} ${task.description}`.toLowerCase();

  if (text.includes("ci") || text.includes("build") || text.includes("lint")) {
    return "infra/tooling";
  }

  if (text.includes("architecture") || text.includes("design") || text.includes("orchestrat")) {
    return "architectural";
  }

  if ((task.requestedModules?.length ?? 0) > 1) {
    return "multi-module";
  }

  return "single-module";
}

export function inferOwners(task: AgentTask): string[] {
  if (task.requestedModules && task.requestedModules.length > 0) {
    return task.requestedModules.filter((name) => name in moduleRegistry);
  }

  const hints = task.fileHints ?? [];
  const matchedOwners = Object.values(moduleRegistry)
    .filter((agent) =>
      hints.some((hint) =>
        agent.descriptor.ownedDirectories.some((dir) => hint.startsWith(dir)),
      ),
    )
    .map((agent) => agent.descriptor.name);

  return matchedOwners.length > 0 ? matchedOwners : ["orchestrator"];
}

function mergeAnalyses(analyses: Record<string, ModuleAnalysis>): string {
  return Object.entries(analyses)
    .map(([name, analysis]) => `${name}: ${analysis.summary}`)
    .join(" ");
}

export function orchestrateTask(task: AgentTask): OrchestrationResult {
  const classification = classifyTask(task);
  const owners = inferOwners(task);

  const analyses = owners.reduce<Record<string, ModuleAnalysis>>((acc, owner) => {
    const agent = moduleRegistry[owner];
    if (agent) {
      acc[owner] = agent.analyzeTask(task);
    }
    return acc;
  }, {});

  const followUps = Object.values(analyses)
    .flatMap((analysis) => analysis.dependencies)
    .filter((value, index, array) => array.indexOf(value) === index)
    .map((dependency) => `Confirm interface assumptions with ${dependency} if shared behavior changes.`);

  return {
    classification,
    owners,
    analyses,
    mergedSummary: mergeAnalyses(analyses),
    followUps,
  };
}
