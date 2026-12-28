import { kind } from "ichor";
export default kind({ model: { box: [0.2, 0.2, 0.2], color: "#c04a3a" }, body: "loose", state: { begun: 0, worth: 1 }, on: { start({ self, world }) { self.begun = world.time; } } });
//# sourceMappingURL=ball.js.map