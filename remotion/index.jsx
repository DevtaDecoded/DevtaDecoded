import React from "react";
import {registerRoot, Composition} from "remotion";
import {Scene} from "./Scene.jsx";

const Root = () => (
  <Composition
    id="Scene"
    component={Scene}
    width={1920}
    height={1080}
    fps={30}
    durationInFrames={90}
    defaultProps={{template: "landscape", camera: "push", frames: 90, index: 0, dates: [], env: null}}
    calculateMetadata={({props}) => ({durationInFrames: props.frames})}
  />
);
registerRoot(Root);
