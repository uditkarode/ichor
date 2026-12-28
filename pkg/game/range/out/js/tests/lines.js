import { test } from "ichor";
export default test({
    place: "yard",
    play({ bot, world, player, expect }) {
        bot.wait(0.3);
        const post = world.thing("post");
        const eyes = world.ray([-6, 1.6, 0], [-6, 1.6, -20]);
        expect(eyes?.what === post && eyes.part === "head", `a line at the height of the eyes meets the head: ${eyes?.part} at ${eyes?.at}`);
        const chest = world.ray([-6, 1.1, 0], { along: [0, 0, -1], meters: 20 });
        expect(chest?.what === post && chest.part === "body" && chest.normal[2] > 0.7, `and lower the body: ${chest?.part} ${chest?.normal}`);
        expect(world.ray([-6, 2.2, 0], [-6, 2.2, -10]) === null, "above the head there is nothing");
        expect(world.ray([-6, 1.1, 0], [-6, 1.1, -10], { people: false }) === null, "nor for a line that goes through people");
        const wall = world.ray([6, 1, 0], [6, 1, -10]);
        expect(wall?.what?.name === "wall" && Math.abs(wall.meters - 4.95) < 0.02 && wall.normal[2] > 0.99, `the wall: ${wall?.meters}`);
        const floor = world.ray([0, 2, 0], [0, -2, 0]);
        expect(floor !== null && floor.what === null && Math.abs(floor.meters - 2) < 0.02 && floor.normal[1] > 0.99, "the level itself");
        expect(world.near([-6, 0, -5], 2).some(x => x === post) && !world.near([0, 0, 0], 2).length, "near a point");
        player.lookAt("wall");
        bot.wait(0.1);
        expect(player.aim()?.what?.name === "wall", `the player aims at what is far: ${player.aim()?.what?.name}`);
    },
});
//# sourceMappingURL=lines.js.map