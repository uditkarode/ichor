import { place, put, zone } from "ichor";
export default place({
    look: "clear",
    areas: { yard: zone([-14, -14], [14, 14]), pen: zone([-1, -20], [1, -18]) },
    things: {
        wall: put("wall", { at: [6, 0, -5], facing: "south" }),
        post: put("guard", { at: [-6, 0, -6], facing: "south" }),
    },
    start: { at: [0, 0, 8], facing: "north" },
    on: {
        press({ key, player, world }) {
            if (key !== "fire")
                return;
            world.state.shots += 1;
            if (player.has("blaster"))
                player.shoot();
        },
        release({ key, world, seconds }) { if (key === "fire")
            world.state.let_go = seconds; },
        tick({ player, world }) { if (player.isDown("fire"))
            world.state.held += 1; },
    },
});
//# sourceMappingURL=yard.js.map