import React from "react";
import {registerRoot, Composition} from "remotion";
import {Demo} from "./Demo.jsx";
registerRoot(() => <Composition id="Demo" component={Demo} width={1920} height={1080} fps={30} durationInFrames={720} defaultProps={{map: null}} />);
