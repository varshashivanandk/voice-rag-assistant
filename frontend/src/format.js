const ACRONYMS = new Set(["hr", "it", "faq", "api"]);

// "hr_policy" -> "HR policy"
export function domainName(domain = "") {
  const words = domain.split("_").map((w) => (ACRONYMS.has(w) ? w.toUpperCase() : w));
  const text = words.join(" ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function plural(count, word) {
  return `${count} ${word}${count === 1 ? "" : "s"}`;
}

export function location({ section, page }) {
  return [section, page ? `page ${page}` : ""].filter(Boolean).join(", ");
}
