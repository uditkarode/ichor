import { test } from "ichor";
export default test({
    place: "yard",
    play({ bot, world, player, expect }) {
        bot.wait(0.5);
        const ball = world.spawn("ball", { at: [1, 2, 0], state: { worth: 5 }, speed: [0, 0, -2] });
        expect(ball.name === "ball_1" && ball.worth === 5 && ball.begun > 0.4, `it has its state and its start rule ran: ${ball.begun}`);
        expect(world.all("ball").length === 1 && world.thing("ball_1") === ball, "it is among all of its kind and has a name");
        bot.wait(1);
        expect(ball.at[1] < 0.3 && ball.at[2] < -1, `it falls and flies on: ${ball.at}`);
        ball.remove();
        expect(ball.removed && world.all("ball").length === 0, "what is removed is gone");
        const brief = world.spawn("ball", { in: "yard", seconds: 0.5, name: "brief" });
        expect(world.isIn(brief, "yard"), "in an area");
        bot.wait(0.6);
        expect(brief.removed, "it goes by itself");
        world.spawn("rare", { at: "yard.west" });
        world.spawn("rare", { next_to: "rare_1" });
        let said = "";
        try {
            world.spawn("rare", { in: "yard" });
        }
        catch (e) {
            said = String(e);
        }
        expect(said.includes("2 spawned rare already"), `more than there can be is refused: ${said}`);
        const guard = world.spawn("guard", { at: "yard.east", name: "scout", facing: "south" });
        guard.lookAt(player);
        bot.wait(1);
        expect(guard.begun && Math.abs(guard.bearing(player)) < 5, `a character begins and faces the player: ${guard.bearing(player)}`);
        guard.goTo("yard.middle");
        bot.waitUntil(() => guard.distance("yard.middle") < 1, "a spawned character walks", 20);
        guard.remove();
        expect(guard.removed && world.all("guard").length === 1, "a character can be removed");
        said = "";
        try {
            for (let i = 0; i < 9; i++)
                world.spawn("guard", { in: "pen" });
        }
        catch (e) {
            said = String(e);
        }
        expect(said.includes("no room for one more guard in pen") || said.includes("4 spawned guard already"), said);
    },
});
//# sourceMappingURL=spawning.js.map