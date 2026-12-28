import { character } from "ichor";
export default character({
    figure: "Male_Adult_02",
    sight: false,
    most: 4,
    state: { hits: 0, heads: 0, begun: false },
    on: {
        start({ self }) { self.begun = true; },
        hit({ self, part }) { self.hits += 1; if (part === "head")
            self.heads += 1; },
    },
});
//# sourceMappingURL=guard.js.map