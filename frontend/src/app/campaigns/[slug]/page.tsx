import PublicCampaignPage from "@/components/pages/PublicCampaignPage";

export function generateStaticParams() {
  return [
    { slug: "nibble-the-playful-kitten" },
    { slug: "skippy-the-friendly-dog" },
    { slug: "baobob-street-puppy" },
    { slug: "mocha-the-siamese" },
  ];
}

export default function Page() {
  return <PublicCampaignPage />;
}
