import { describe, expect, it } from "vitest";
import { clock, compass, percent, plain, planName, taskLabel, unbroken } from "./format";

describe("labels", () => {
  it("writes times as minutes and seconds", () => {
    expect([clock(0), clock(65.9), clock(1800), clock(-4)]).toEqual(["00:00", "01:05", "30:00", "00:00"]);
  });
  it("names where the wind comes from", () => {
    expect([0, 45, 224, 270, 359].map(compass)).toEqual(["N", "NE", "SW", "W", "N"]);
  });
  it("turns codes into words", () => {
    expect(taskLabel("search-C6-r1")).toBe("search C6");
    expect(plain("BATTERY_FAULT")).toBe("battery fault");
    expect(planName("P-clear")).toBe("Smoke-clear routes");
    expect(percent(0.274)).toBe("27\u00a0%");
    expect(unbroken("risk 28 %, then 0 %")).toBe("risk 28\u00a0%, then 0\u00a0%");
  });
});
