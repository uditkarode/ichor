import { test } from "ichor";
export default test({
    place: "yard",
    play({ bot, world, player, expect }) {
        bot.wait(0.3);
        const post = world.thing("post"), wall = world.thing("wall");
        const fast = world.spawn("arrow", { at: [6, 1.2, 0], speed: [0, 0, -100] });
        bot.wait(0.2);
        expect(fast.met === "wall" && fast.at[2] > wall.at[2] && fast.at[2] < wall.at[2] + 0.6, `a wall stops an arrow at 100 m/s: ${fast.met} at ${fast.at}`);
        const at_post = world.spawn("arrow", { at: [-6, 1.2, 0], speed: [0, 0, -100] });
        const at_head = world.spawn("arrow", { at: [-6, 1.68, 0], speed: [0, 0, -100] });
        bot.wait(0.2);
        expect(at_post.met === "post" && at_post.part === "body" && at_head.part === "head", `someone does too: ${at_post.met} ${at_post.part} ${at_head.part}`);
        expect(post.hits === 2 && post.heads === 1, `and is told: ${post.hits}`);
        const floor = world.spawn("ball", { at: [0, 1.5, 0] }), thrown = world.spawn("ball", { at: [-6, 1.2, -3], speed: [0, 1, -8] });
        bot.wait(1);
        expect(floor.met === "level" && floor.up > 0.9, `what is loose tells what it struck: ${floor.met} ${floor.up}`);
        expect(thrown.met === "post" && post.hits > 2, `also when that is someone: ${thrown.met}`);
        const off = at_post.distance(post);
        post.goTo("yard.middle");
        bot.wait(2);
        expect(post.distance([-6, 0, -6]) > 1 && Math.abs(at_post.distance(post) - off) < 0.05 && !at_post.removed, "an arrow goes along with whom it is in");
        for (let i = 0; i < 20; i++) {
            const a = world.spawn("arrow", { at: [6, 1.2, 0], speed: [0, 0, -100], seconds: 0.3 });
            bot.wait(0.05);
            expect(a.at[2] > wall.at[2], "every one");
        }
        player.give(world.spawn("blaster", { at: player.at }));
        bot.waitUntil(() => post.distance("yard.middle") < 0.6, "they arrive", 20);
        bot.wait(0.5);
        bot.lookAt("post");
        bot.wait(0.3);
        const shot = player.launch("arrow", 60);
        bot.waitUntil(() => shot.met !== "", "an arrow of the player gets there", 2);
        expect(shot.met === "post", `it hits whom the player aims at: ${shot.met}`);
    },
});
//# sourceMappingURL=flying.js.map