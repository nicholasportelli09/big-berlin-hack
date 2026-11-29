import { AbsoluteFill, Composition, useCurrentFrame } from "remotion";
import { EV, FPS, FRAMES } from "../timeline.mjs";
import { Film } from "./Film";
import { Arch } from "./Arch";
import { C } from "./kit";
/** The architecture shot alone on the stage, with stand-ins for the screens before and after (for stills while building). */
const ArchOnly = () => { const f = useCurrentFrame() + EV.breath - 30; return <AbsoluteFill style={{ background: C.snow }}><Arch f={f} before={<AbsoluteFill style={{ background: C.sosBg }} />} after={<AbsoluteFill style={{ background: C.sky }} />} /></AbsoluteFill>; };
/** Laid out at 1920 x 1080; rendered with --scale=2 for 3840 x 2160. */
export const Root = () => (<>
  <Composition id="Summit" component={Film} durationInFrames={FRAMES} fps={FPS} width={1920} height={1080} />
  <Composition id="Arch" component={ArchOnly} durationInFrames={FRAMES - EV.breath + 30} fps={FPS} width={1920} height={1080} />
</>);
