import { kind } from "ichor";
export default kind({
    model: { box: [0.2, 0.2, 0.2], color: "#c04a3a" },
    body: "loose",
    state: { begun: 0, worth: 1, met: "", up: 0 },
    on: {
        start({ self, world }) { self.begun = world.time; },
        hit({ self, other, normal }) { if (self.met === "") {
            self.met = other?.name ?? "level";
            self.up = normal[1];
        } },
    },
});
//# sourceMappingURL=ball.js.map