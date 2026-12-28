import { kind } from "ichor";
export default kind({
    model: { box: [0.02, 0.02, 0.7], color: "#caa36a" },
    body: "flying",
    most: 12,
    state: { met: "", part: "" },
    on: { hit({ self, other, part }) { self.met = other?.name ?? "level"; self.part = part ?? ""; } },
});
//# sourceMappingURL=arrow.js.map