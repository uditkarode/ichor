import { cutscene } from "ichor"

export default cutscene({
  place: "museum",
  shots: [
    {
      camera: { look: "bruno", from: "main.west", up: 2.7, fov: 52 }, to: { look: "bruno", from: "main.north", up: 1.7, fov: 34 }, seconds: 6,
      says: [null, "The Halden Museum, late at night."],
      do: ({ world }) => { world.camera.fade("#000000", { seconds: 0 }); world.camera.fade(null, { seconds: 1.5 }); world.thing("bruno").goTo("main.west") },
    },
    { camera: { look: "bruno", size: "chest", from: 25, follow: true }, says: ["bruno", "The main hall is quiet."] },
    { camera: { look: "diamond", from: "vault.south", up: 1.35, fov: 24 }, to: { look: "diamond", from: "vault.middle", up: 1.25, fov: 20 }, says: [null, "The museum keeps a famous blue diamond in its vault."] },
    { camera: { look: "ines", over: "player" }, do: ({ world, player }) => { player.lookAt("ines"); world.thing("ines").lookAt(player) }, says: [["ines", "The guards are inside. They can't see you in the dark."], ["player", "Good. Let's get that diamond."]] },
  ],
  end: ({ world }) => { world.talk("plan") },
})
