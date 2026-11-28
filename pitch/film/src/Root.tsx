import { Composition } from "remotion";
import { FPS, FRAMES } from "../timeline.mjs";
import { Film } from "./Film";
/** Laid out at 1920 x 1080; rendered with --scale=2 for 3840 x 2160. */
export const Root = () => <Composition id="Summit" component={Film} durationInFrames={FRAMES} fps={FPS} width={1920} height={1080} />;
