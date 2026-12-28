import { cutscene } from "ichor"

export default cutscene({
  place: "museum",
  shots: [
    {
      camera: { look: "bruno", from: "main.west", up: 2.7, fov: 52 }, to: { look: "bruno", from: "main.north", up: 1.7, fov: 34 }, seconds: 6,
      says: [null, "The Halden Museum. Twenty past two."],
      do: ({ world }) => { world.camera.fade("#000000", { seconds: 0 }); world.camera.fade(null, { seconds: 1.5 }); world.thing("bruno").goTo("main.west") },
    },
    { camera: { look: "bruno", size: "chest", from: 25, follow: true }, says: ["bruno", "Main hall. All quiet."] },
    { camera: { look: "diamond", from: "vault.south", up: 1.35, fov: 24 }, to: { look: "diamond", from: "vault.middle", up: 1.25, fov: 20 }, says: [null, "The blue diamond of Halden. Nobody has touched it for ninety years."] },
    { camera: { look: "ines", over: "player" }, do: ({ world, player }) => { player.lookAt("ines"); world.thing("ines").lookAt(player) }, says: [["ines", "Two guards. They hate the dark."], ["player", "And I like it."]] },
  ],
  end: ({ world }) => { world.talk("plan") },
})
