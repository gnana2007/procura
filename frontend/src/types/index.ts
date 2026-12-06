export type Snap = Record<string, any>;
export const money = (c?: number) => c == null ? "—" : (c / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });
export const label = (id: string) => ({ greenpack: "GreenPack Supplies", urbancart: "UrbanCart Retail", freshbox: "FreshBox Distribution" } as Record<string, string>)[id] ?? id;
