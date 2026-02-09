export function startOfWeek(date: Date) {
  const d = new Date(date);
  const day = d.getDay();
  const diff = (day + 6) % 7;
  d.setDate(d.getDate() - diff);
  d.setHours(0, 0, 0, 0);
  return d;
}

export function isSameWeek(date: Date, compareTo: Date) {
  return startOfWeek(date).getTime() === startOfWeek(compareTo).getTime();
}

export function formatDateShort(value: string) {
  const d = new Date(value);
  return d.toLocaleDateString();
}
