export type TaskType =
  | "local-change"
  | "interface-check"
  | "infra"
  | "architecture"
  | "ownership-check";

export type TaskClassification =
  | "single-module"
  | "multi-module"
  | "infra/tooling"
  | "architectural";

export interface AgentTask {
  title: string;
  description: string;
  fileHints?: string[];
  requestedModules?: string[];
}

export interface McpRequest {
  fromAgent: string;
  toAgent: string;
  taskType: TaskType;
  question: string;
  relevantRefs: string[];
  expectedOutput: Record<string, string>;
  blocking: boolean;
}

export interface ModuleAnalysis {
  summary: string;
  relevantFiles: string[];
  localReasoning: string;
  dependencies: string[];
  risks: string[];
  recommendedValidation: string[];
  escalationNotes?: string;
}

export interface ModuleDescriptor {
  name: string;
  ownedDirectories: string[];
  purpose: string;
  publicInterfaces: string[];
  invariants: string[];
  testCommands: string[];
  buildCommands: string[];
  dependencies: string[];
  sensitiveFiles: string[];
}

export interface ModuleAgent {
  descriptor: ModuleDescriptor;
  analyzeTask(task: AgentTask): ModuleAnalysis;
}

export interface OrchestrationResult {
  classification: TaskClassification;
  owners: string[];
  analyses: Record<string, ModuleAnalysis>;
  mergedSummary: string;
  followUps: string[];
}
