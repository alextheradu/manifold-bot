const EST_TIME_ZONE = "EST";

const estTimeFormatter = new Intl.DateTimeFormat("en-US", {
  hour: "2-digit",
  minute: "2-digit",
  hour12: true,
  timeZone: EST_TIME_ZONE,
});

const estTimeWithSecondsFormatter = new Intl.DateTimeFormat("en-US", {
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
  hour12: true,
  timeZone: EST_TIME_ZONE,
});

interface FormatEstTimeOptions {
  includeSeconds?: boolean;
  includeZone?: boolean;
}

export function formatEstTime(
  value: string | number | Date,
  { includeSeconds = false, includeZone = true }: FormatEstTimeOptions = {},
) {
  const date = value instanceof Date ? value : new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "—";
  }

  const formatter = includeSeconds ? estTimeWithSecondsFormatter : estTimeFormatter;
  const formatted = formatter.format(date);

  return includeZone ? `${formatted} EST` : formatted;
}
