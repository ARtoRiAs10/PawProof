import Link from "next/link";
import { siteConfig } from "@/config/site";

export default function NotFound() {
  return (
    <div className="container" style={{ paddingTop: "3rem" }}>
      <div className="state-card">
        <h1>{siteConfig.common.notFoundTitle}</h1>
        <p>{siteConfig.common.notFoundBody}</p>
        <Link href="/" className="btn btn-primary">
          {siteConfig.common.backHome}
        </Link>
      </div>
    </div>
  );
}
