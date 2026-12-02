import { ui } from "@shared/i18n";

type NamedProduct = { name: string; dataLabel?: string };

export function productName(product: NamedProduct) {
  return product.dataLabel === "SAMPLE" ? ui(product.name) : product.name;
}

export function brandName(product: { brand: string; dataLabel?: string }) {
  return product.dataLabel === "SAMPLE" ? ui(product.brand) : product.brand;
}

export function twinSummary(twin: { id: string; summary: string }) {
  return ["twn_consumer_a", "twn_consumer_b"].includes(twin.id) ? ui(twin.summary) : twin.summary;
}
