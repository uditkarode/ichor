export default ({ bot, world }) => {
    const out = [];
    bot.wait(0.5);
    world.spawn("ball", { at: [0, 0, 0] });
    world.restart();
    bot.wait(0.02);
    out.push(world.time, world.all("ball").length);
    bot.wait(0.2);
    out.push(world.time, world.all("ball").length);
    return out;
};
//# sourceMappingURL=run.js.map