export function formatMoney(amount: string | number, currency = "INR"): string {
  const numeric = typeof amount === "string" ? Number(amount) : amount;
  if (Number.isNaN(numeric)) {
    return `${currency} 0.00`;
  }
  const locale = currency === "INR" ? "en-IN" : "en-US";
  const smallFx = Math.abs(numeric) > 0 && Math.abs(numeric) < 20;
  try {
    return new Intl.NumberFormat(locale, {
      style: "currency",
      currency,
      minimumFractionDigits: smallFx ? 4 : 2,
      maximumFractionDigits: smallFx ? 4 : 2,
    }).format(numeric);
  } catch {
    return `${currency} ${numeric.toFixed(smallFx ? 4 : 2)}`;
  }
}
