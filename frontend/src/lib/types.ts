export type Finding = {
  id: number;
  check_type: string;
  severity: string;
  message: string;
  details: Record<string, unknown>;
  created_at: string;
};

export type Bill = {
  id: number;
  ocr_text: string;
  ocr_items: { description: string; amount: number }[];
  ocr_total_rm: number | null;
  ocr_confidence: number | null;
  corrected_items: { description: string; amount: number }[] | null;
  corrected_total_rm: number | null;
  confirmed: boolean;
  redacted_fields: string[];
  redacted_image_url: string;
};

export type CampaignImage = {
  id: number;
  kind: string;
  width: number;
  height: number;
  mime: string;
  url: string;
};

export type Campaign = {
  id: number;
  rescuer_id: number;
  rescuer_name?: string | null;
  slug: string;
  pet_name: string;
  species: string;
  breed: string;
  pet_age: string;
  story: string;
  vet_clinic: string;
  goal_rm: number | null;
  bill_total_rm: number | null;
  status: string;
  risk_level: string;
  created_at: string;
  updated_at: string;
  submitted_at: string | null;
  decided_at: string | null;
  public_at: string | null;
  images: CampaignImage[];
  bill: Bill | null;
  findings: Finding[];
  raised_rm: number;
};

export type ReviewAction = {
  id: number;
  campaign_id: number;
  reviewer_id: number;
  reviewer_name: string | null;
  action: string;
  reason: string;
  created_at: string;
};

export type AuditEntry = {
  id: number;
  actor_id: number | null;
  action: string;
  details: Record<string, unknown>;
  created_at: string;
};

export type ReviewDetail = Campaign & {
  review_actions: ReviewAction[];
  audit_logs: AuditEntry[];
};

export type DonorUpdate = {
  id: number;
  body: string;
  author_name: string;
  created_at: string;
};

export type PublicCampaignCard = {
  slug: string;
  pet_name: string;
  species: string;
  breed: string;
  goal_rm: number | null;
  bill_total_rm: number | null;
  raised_rm: number;
  cover_image_url: string | null;
  created_at: string;
};

export type PublicCampaign = {
  slug: string;
  pet_name: string;
  species: string;
  breed: string;
  pet_age: string;
  story: string;
  vet_clinic: string;
  rescuer_name: string;
  goal_rm: number | null;
  bill_total_rm: number | null;
  raised_rm: number;
  progress_pct: number;
  cost_breakdown: { description: string; amount_rm: number }[];
  image_urls: string[];
  bill_image_url: string | null;
  updates: DonorUpdate[];
  public_at: string | null;
  sandbox_payments: boolean;
};
