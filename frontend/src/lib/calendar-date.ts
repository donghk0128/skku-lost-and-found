/** Compare calendar days in the device's timezone, allowing every time today. */
export function isAfterCalendarDay(value: Date, maximumDate: Date): boolean {
  return (
    new Date(value.getFullYear(), value.getMonth(), value.getDate()).getTime() >
    new Date(
      maximumDate.getFullYear(),
      maximumDate.getMonth(),
      maximumDate.getDate(),
    ).getTime()
  );
}
