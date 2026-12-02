import { formatNumber, formatPercent, formatRatioPercent } from "./labels";

export function formatCard(key: string, value: number | null | undefined): string {
  if (value === null || value === undefined) {
    return "—";
  }
  if (key === "gross_margin") {
    return formatRatioPercent(value);
  }
  if (key === "collection_rate") {
    return formatPercent(value);
  }
  if (key.endsWith("_count")) {
    return `${formatNumber(value)} 个`;
  }
  return `¥ ${formatNumber(Number(value) / 10000, 1)} 万`;
}
