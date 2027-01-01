import { test } from "ichor"

export default test({
  place: "yard",
  play({ bot, world, player, expect }) {
    bot.wait(0.3)
    player.give(world.spawn("blaster", { at: player.at }))
    const ball = world.spawn("ball", { at: [1, 3, 0], state: { worth: 9 }, speed: [0.5, 0, -1] })
    world.spawn("ball", { at: [1, 3.3, 0.1], seconds: 2.4 })
    const scout = world.spawn("guard", { at: [3, 0, 4], name: "scout", items: ["blaster"], state: { hits: 5 } })
    scout.goTo([-3, 0, 4])
    scout.aimAt(player)
    const stuck = world.spawn("arrow", { at: [-6, 1.2, -2], speed: [0, 0, -60] })
    world.thing("post").push([0, 0, 1])
    bot.wait(0.2)
    world.spawn("arrow", { at: [-14, 9, 10], speed: [6, 2, 0], name: "high" })
    expect(stuck.met === "post", `an arrow is in someone: ${stuck.met}`)

    const what = () => JSON.stringify([world.time, world.random(), ...world.all("ball"), ...world.all("guard"), ...world.all("arrow"), ...world.all("blaster")], (k, v) => (v !== null && typeof v === "object" && "kind" in v ? [v.name, v.at, v.heading, v.kind === "guard" ? [v.hits, v.posture, v.on_target, v.items.length] : v.kind === "ball" ? [v.worth, v.met] : null] : k === "" || typeof v !== "function" ? v : null))
    const run = () => { const all: string[] = []; for (let i = 0; i < 150; i++) { bot.wait(1 / 60); all.push(what()) } return all }
    bot.wait(0.05)
    const checkpoint = world.snapshot({ exact: true })
    const first = run()
    // All that happens after it is undone by the load.
    ball.remove()
    scout.remove()
    world.spawn("ball", { at: [4, 0, 4], name: "late" })
    world.spawn("rare", { in: "yard" })
    world.restore(checkpoint)
    bot.wait(1 / 60)
    const second = run()
    const odd = first.findIndex((x, i) => x !== second[i])
    expect(odd < 0, `it goes on as before from tick ${odd}: ${first[odd]} and ${second[odd]}`)

    world.restore(checkpoint)
    bot.wait(1 / 60)
    expect(world.all("ball").length === 2 && world.all("rare").length === 0, `only what was there then: ${world.all("ball").map(b => b.name)}`)
    const same = world.all("ball").find(b => b.worth === 9), again = world.all("guard").find(g => g.name === "scout")
    expect(same !== undefined && again !== undefined && again.hits === 5 && again.has("blaster"), "they have their state and what they carry")
    if (!same || !again) return
    // Rules run for them as before.
    again.wait(20)
    world.spawn("arrow", { at: [again.at[0], 1.1, again.at[2] - 2], speed: [0, 0, 50] })
    bot.wait(0.2)
    expect(again.hits === 6, `the hit rule of a loaded character: ${again.hits}`)
    bot.waitUntil(() => same.met === "level", "the hit rule of a loaded thing", 2)
    bot.waitUntil(() => world.all("ball").length === 1, "and the other one goes when its seconds are over", 3)
    expect(world.spawn("ball", { at: [0, 0, 3] }).name === "ball_3", "new ones have names of their own")
  },
})
