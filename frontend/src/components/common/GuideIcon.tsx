const paths = {
  menu: "M4 3h16v18H4z M8 8h8 M8 12h8 M8 16h4",
  pin: "M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0 M15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
  clock: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M12 6v6l4 2",
  inspection: "M9 5H5v17h14V5h-4 M9 3h6v4H9z M8 14l3 3 5-6",
  travel: "M3 6l6-3 6 3 6-3v15l-6 3-6-3-6 3z M9 3v15 M15 6v15",
  transit: "M5 18V6q0-3 3-3h8q3 0 3 3v12H5z M5 12h14 M5 7h14 M8 15h1m6 0h1 M8 18l-2 3m10-3 2 3",
  bicycle_parking: "M9 16a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M23 16a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M5 16l5-8h6l-4 8H5 M12 16 8 5H6 M19 16 15 4h4",
  car_parking: "M4 3h16v18H4z M10 17V7h3a3 3 0 0 1 0 6h-3",
  sources: "M2 7l10-5 10 5-10 5z M2 12l10 5 10-5 M2 17l10 5 10-5",
};

export function GuideIcon({ name }: { name: keyof typeof paths }) {
  return <svg className="sal-guide-icon" data-icon={name} aria-hidden="true" width="20" height="20"
    viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
    strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]} /></svg>;
}
