import { test } from "ichor";
export default test({
    place: "yard",
    play({ bot, world, player, expect }) {
        bot.wait(0.3);
        const open = world.spawn("ball", { at: [6, 0, -3.5] }), hidden = world.spawn("ball", { at: [6, 0, -6.5] });
        const guard = world.spawn("guard", { at: [4, 0, -2.5], name: "near_one" });
        bot.wait(0.3);
        const reached = world.blast([6, 0, -4.4], { meters: 4, speed: 8 });
        expect(reached.includes(open) && reached.includes(guard) && !reached.includes(hidden), `a wall is a cover: ${reached.map(x => x.name)}`);
        bot.wait(0.3);
        expect(guard.posture === "lies" && open.distance([6, 0, -3.5]) > 0.5 && hidden.distance([6, 0, -6.5]) < 0.05, `they fall and fly: ${guard.posture}`);
        const from = [...player.at];
        player.push([5, 3, 0]);
        bot.wait(0.1);
        expect(player.at[1] > 0.1, `the player goes up: ${player.at}`);
        bot.wait(1);
        expect(player.at[0] - from[0] > 0.5 && player.at[1] < 0.05, `and aside: ${player.at}`);
        const post = world.thing("post"), stood = [...post.at];
        post.push([0, 0, 4]);
        bot.wait(1);
        expect(post.at[2] - stood[2] > 0.4 && post.posture === "stands", `a character slides and stays up: ${post.at}`);
    },
});
//# sourceMappingURL=blasts.js.map