// SPDX-License-Identifier: AGPL-3.0-only
import "./product-links.css";

const pages = [
  ["/overview/", "Product tour"],
  ["/privacy/", "Privacy Policy"],
  ["/terms/", "Terms of Service"],
] as const;

export function ProductLinks() {
  return (
    <nav className="kr-product-links" aria-label="Product information">
      {pages.map(([url, title]) => (
        <a key={url} href={url} aria-current={location.pathname === url ? "page" : undefined}>
          {title}
        </a>
      ))}
    </nav>
  );
}
