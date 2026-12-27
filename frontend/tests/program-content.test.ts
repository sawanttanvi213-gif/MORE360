import { describe, expect, it } from "vitest";
import { FIELD_TRIPS, SAMPLE_ANSWERS, SAMPLE_INTERESTS, SAMPLE_TRIPS, SHOW_IDEAS, TRIP_RATINGS, tripResult } from "@/lib/program-content";

describe("program content", () => {
  it("holds the eight trips and the eight show ideas", () => {
    expect(new Set(FIELD_TRIPS).size).toBe(8);
    expect(new Set(SHOW_IDEAS.map((s) => s.name)).size).toBe(8);
  });
  it("has a sample rating from every sample answer for every trip", () => {
    for (const t of FIELD_TRIPS) { expect(SAMPLE_TRIPS[t]).toHaveLength(TRIP_RATINGS.length); expect(SAMPLE_TRIPS[t].reduce((n, c) => n + c, 0)).toBe(SAMPLE_ANSWERS); }
    expect(SAMPLE_INTERESTS.reduce((n, a) => n + a.value, 0)).toBe(SAMPLE_ANSWERS);
  });
  it("leaves out people who did not attend", () => {
    expect(tripResult([3, 1, 2, 1, 1, 9])).toEqual({ went: 8, liked: 50 });
    expect(tripResult([0, 0, 0, 0, 0, 4]).liked).toBeNull();
  });
});
