import { describe, expect, it } from "vitest";
import { areaOf } from "@/lib/focus";

describe("areaOf", () => {
  it("tells MOREtv apart from the rest of Marketing", () => {
    expect(areaOf("MARKETING", "MOREtv Season 2")).toBe("moretv");
    expect(areaOf("MARKETING", "Quarterly Print Magazine")).toBe("marketing");
  });
  it("places youth work and leaves other departments out", () => {
    expect(areaOf("YOUTH", "Youth Alumni Venture Fund")).toBe("youth");
    expect(areaOf("REALESTATE", "Riverside Duplex Renovation")).toBeNull();
    expect(areaOf(undefined, "MOREtv Season 2")).toBeNull();
  });
});
