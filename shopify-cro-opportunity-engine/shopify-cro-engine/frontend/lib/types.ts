export type Category = "homepage" | "catalog" | "collections" | "pdp" | "cart" | "merchandising";

export interface Opportunity {
  id: string;
  category: Category;
  title: string;
  problem: string;
  evidence: string[];
  recommendation: string;
  impact: number;
  confidence: number;
  effort: number;
  affected_urls: string[];
  priority_score: number;
}

export interface CategoryScore {
  category: Category;
  score: number;
  checks_passed: number;
  checks_total: number;
  notes: string[];
}

export interface AuditReport {
  brand_domain: string;
  overall_cro_score: number;
  category_scores: CategoryScore[];
  opportunities: Opportunity[];
  top_opportunity_ids: string[];
  crawl_summary: {
    products_sampled?: number;
    collections_sampled?: number;
    pdp_pages_sampled?: number;
    shopify_confidence_signals?: string[];
    crawl_warnings?: string[];
  };
  generated_at: number;
}

export interface ComparisonGap {
  topic: string;
  brand_state: string;
  competitor_state: string;
  who_is_better: "brand" | "competitor" | "tie";
  evidence: string[];
}

export interface CompetitorComparison {
  brand_domain: string;
  competitor_domain: string;
  brand_overall_score: number;
  competitor_overall_score: number;
  gaps: ComparisonGap[];
  summary: string;
}

export interface ExperimentBrief {
  opportunity_id: string;
  title: string;
  hypothesis: string;
  control_description: string;
  variant_description: string;
  primary_metric: string;
  guardrail_metrics: string[];
  estimated_baseline_conversion_rate: number | null;
  estimated_sample_size_per_variant: number | null;
  estimated_duration_days: number | null;
  success_criteria: string;
  risks: string[];
  implementation_notes: string;
}

export type JobStatus = "queued" | "crawling" | "analyzing" | "comparing" | "done" | "error";

export interface AuditJob {
  job_id: string;
  status: JobStatus;
  progress_pct: number;
  message: string;
  audit: AuditReport | null;
  competitor_audit: AuditReport | null;
  comparison: CompetitorComparison | null;
  experiment_briefs: ExperimentBrief[];
  error: string | null;
  created_at: number;
}

export interface AuditRequest {
  url: string;
  competitor_url?: string;
  generate_experiment_briefs?: boolean;
  daily_sessions_estimate?: number;
}
