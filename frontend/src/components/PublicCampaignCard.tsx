import Link from "next/link";
import { formatRM, progressPercent, truncate } from "@/lib/format";
import { ProgressBar } from "./ProgressBar";

export type PublicCampaignCardData = {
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

export function PublicCampaignCard({ campaign }: { campaign: PublicCampaignCardData }) {
  const pct = progressPercent(campaign.raised_rm, campaign.goal_rm);
  return (
    <article className="card campaign-card">
      <div className="campaign-card-media">
        {campaign.cover_image_url ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={campaign.cover_image_url}
            alt={`Demo photo of ${campaign.pet_name}`}
            loading="lazy"
          />
        ) : (
          <div className="media-placeholder">No photo yet</div>
        )}
      </div>
      <div className="campaign-card-body">
        <h3>{campaign.pet_name}</h3>
        <p className="muted small">
          {[campaign.species, campaign.breed].filter(Boolean).join(" · ")}
        </p>
        <p className="raised-line">
          <strong>{formatRM(campaign.raised_rm)}</strong> raised of{" "}
          {formatRM(campaign.goal_rm ?? 0)}
        </p>
        <ProgressBar percent={pct} label={`${campaign.pet_name} funding progress`} />
        <div className="card-footer">
          <span className="muted small">{pct}% funded</span>
          <Link href={`/campaigns/${campaign.slug}`} className="btn btn-primary btn-small">
            View campaign
          </Link>
        </div>
      </div>
    </article>
  );
}
