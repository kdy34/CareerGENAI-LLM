// Mirrors backend/app/schemas/api.py (contracts/openapi.yaml).

export type Importance = "core" | "nice";
export type RequirementsSource = "role_profile" | "job_posting" | "ai_inferred" | "none";

export interface MatchedSkill {
  skill: string;
  category: string;
  evidence: string;
  importance: Importance | "extra";
  inferred_from: string | null;
}

export interface BulletImprovement {
  original: string;
  improved: string;
  reason: string;
}

export interface RoadmapPhase {
  phase: number;
  title: string;
  weeks: number;
  goal: string;
  actions: string[];
  skills: string[];
}

export interface ProjectIdea {
  title: string;
  description: string;
  skills: string[];
  difficulty: "beginner" | "intermediate" | "advanced";
  weeks: number;
}

export interface AnalysisResult {
  schema_version: number;
  summary: string;
  requirements: { skill: string; importance: Importance }[];
  matched: MatchedSkill[];
  missing_core: string[];
  missing_nice: string[];
  bullets: BulletImprovement[];
  roadmap: RoadmapPhase[];
  projects: ProjectIdea[];
  warnings: string[];
}

export interface Analysis {
  id: string;
  target_role: string;
  requirements_source: RequirementsSource;
  score: number;
  model: string;
  prompt_version: string;
  is_fallback: boolean;
  created_at: string;
  expires_at: string;
  result: AnalysisResult;
}

export interface AnalysisCreated {
  id: string;
  delete_token: string;
  analysis: Analysis;
}

export interface Role {
  id: string;
  name: string;
  description: string;
}
