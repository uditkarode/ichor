import { test } from "ichor";
export default test({
    place: "yard",
    play({ bot, world, expect }) {
        const names = () => world.all("ball").map(b => `${b.name} ${b.at.map(v => v.toFixed(3)).join()}`).join(" ");
        for (let i = 0; i < 40; i++)
            world.spawn("ball", { in: "yard", speed: [world.random(-2, 2), 4, 0] });
        bot.wait(2);
        expect(world.all("ball").length === 40, names());
        for (let round = 0; round < 5; round++) {
            for (const b of world.all("ball").slice(0, 30))
                b.remove();
            for (let i = 0; i < 30; i++)
                world.spawn("ball", { in: "yard" });
            bot.wait(0.2);
        }
        expect(world.all("ball").length === 40 && new Set(world.all("ball").map(b => b.name)).size === 40, "spare ones come around again");
    },
});
//# sourceMappingURL=again.js.map