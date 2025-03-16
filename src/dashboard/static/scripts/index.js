"use strict";

import * as header from "./header.js";
import * as map from "./map.js";
import * as timeline from "./timeline.js";
import * as performance from "./performance.js";
import * as explainability from "./explainability.js";

/*********/
/* model */
/*********/

let model = {
  preventEscape: false,
  loading: false,
  currentStation: null,
  currentModel: null,
  header: header.model,
  map: map.model,
  timeline: timeline.model,
  performance: performance.model,
  explainability: explainability.model,
};

const initialMsg = {
  type: "UpdateCurrentStation",
  data: "05090003",
};

/**********/
/* update */
/**********/

async function update(model, msg, dispatch) {
  switch (msg.type) {
    case "HeaderMsg":
      return {
        ...model,
        header: await header.update(model.header, msg.data, dispatch),
      };
    case "MapMsg":
      return {
        ...model,
        map: await map.update(model.map, msg.data, dispatch),
      };
    case "TimelineMsg":
      return {
        ...model,
        timeline: await timeline.update(model.timeline, msg.data, dispatch),
      };
    case "PerformanceMsg":
      return {
        ...model,
        performance: await performance.update(
          model.performance,
          msg.data,
          dispatch,
        ),
      };
    case "ExplainabilityMsg":
      return {
        ...model,
        explainability: await explainability.update(
          model.explainability,
          msg.data,
          dispatch,
        ),
      };
    case "UpdateCurrentStation":
      dispatch({
        type: "MapMsg",
        data: { type: "UpdateCurrentStation", data: msg.data },
      });
      dispatch({
        type: "TimelineMsg",
        data: { type: "UpdateCurrentStation", data: msg.data },
      });
      dispatch({
        type: "PerformanceMsg",
        data: { type: "UpdateCurrentStation", data: msg.data },
      });
      dispatch({
        type: "ExplainabilityMsg",
        data: { type: "UpdateCurrentStation", data: msg.data },
      });
      return { ...model, currentStation: msg.data };
    case "UpdateCurrentModel":
      dispatch({
        type: "MapMsg",
        data: { type: "UpdateCurrentModel", data: msg.data },
      });
      dispatch({
        type: "TimelineMsg",
        data: { type: "UpdateCurrentModel", data: msg.data },
      });
      dispatch({
        type: "PerformanceMsg",
        data: { type: "UpdateCurrentModel", data: msg.data },
      });
      dispatch({
        type: "ExplainabilityMsg",
        data: { type: "UpdateCurrentModel", data: msg.data },
      });
      return { ...model, currentModel: msg.data };
    default:
      return model;
  }
}

function dispathCheckEscape(event, dispatch) {
  if (!model.preventEscape) {
    if (
      event.type == "click" ||
      (event.type == "keydown" && event.key == "Escape")
    ) {
      dispatch({
        type: "HeaderMsg",
        data: { type: "CheckEscape", data: event },
      });
      dispatch({ type: "MapMsg", data: { type: "CheckEscape", data: event } });
      dispatch({
        type: "TimelineMsg",
        data: { type: "CheckEscape", data: event },
      });
      dispatch({
        type: "TimelineMsg",
        data: { type: "CheckEscape", data: event },
      });
    }
  }
}

/********/
/* view */
/********/

async function initView(dispatch) {
  await injectSvgSprite();
  header.initView(dispatch);
  document.body.appendChild(document.createElement("main"));
  map.initView(dispatch);
  timeline.initView(dispatch);
  performance.initView(dispatch);
  explainability.initView(dispatch);
  document.body.addEventListener("keydown", (event) =>
    dispathCheckEscape(event, dispatch),
  );
}

async function injectSvgSprite() {
  if (!document.getElementById("svg-sprite")) {
    const resp = await fetch("/static/assets/icons.svg");
    const sprite = await resp.text();
    document.body.insertAdjacentHTML("beforebegin", sprite);
  }
}

async function view(msg, model, dispatch) {
  switch (msg.type) {
    case "HeaderMsg":
      await header.view(model.header, dispatch);
    case "MapMsg":
      await map.view(model.map, dispatch);
    case "TimelineMsg":
      await timeline.view(model.timeline, dispatch);
    case "PerformanceMsg":
      await performance.view(model.performance, dispatch);
    case "ExplainabilityMsg":
      await explainability.view(model.explainability, dispatch);
  }
  loadingView(model);
}

function loadingView(model) {
  const loading =
    model.loading |
    model.header.loading |
    model.map.loading |
    model.timeline.loading |
    model.performance.loading |
    model.explainability.loading;
  if (loading) {
    if (
      document.querySelector("link[rel~='icon']").href !=
      "/static/assets/loading.svg"
    ) {
      document.querySelector("link[rel~='icon']").href =
        "/static/assets/loading.svg";
    }
  } else {
    if (
      document.querySelector("link[rel~='icon']").href !=
      "/static/assets/favicon.svg"
    ) {
      document.querySelector("link[rel~='icon']").href =
        "/static/assets/favicon.svg";
    }
  }
}

/********/
/* init */
/********/

async function init() {
  const dispatch = async (msg) => {
    setTimeout(async () => {
      model = await update(model, msg, dispatch);
      console.log(msg, model);
      await view(msg, model, dispatch);
    }, 10);
  };

  await initView(dispatch);
  [
    initialMsg,
    header.initialMsg,
    map.initialMsg,
    timeline.initialMsg,
    performance.initialMsg,
    explainability.initialMsg,
  ].forEach((msg) => {
    if (msg) {
      dispatch(msg);
    }
  });
}

window.addEventListener("load", init);
