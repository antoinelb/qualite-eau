import { create } from "./utils.js";

import * as d3 from "https://cdn.jsdelivr.net/npm/d3@7/+esm";

/*********/
/* model */
/*********/

export const model = {
  loading: false,
  data: null,
  currentStation: null,
  currentFeature: "ss (mg/l)",
};

export const initialMsg = {
  type: "TimelineMsg",
  data: { type: null },
};

/**********/
/* update */
/**********/

export async function update(model, msg, dispatch) {
  dispatch = createDispatch(dispatch);
  switch (msg.type) {
    case "UpdateCurrentStation":
      dispatch({ type: "GetData", data: msg.data });
      return { ...model, currentStation: msg.data };
    case "GetData":
      getData(dispatch, msg.data);
      return { ...model, loading: true };
    case "GotData":
      return {
        ...model,
        loading: false,
        data: {
          quality: msg.data.quality.map((d) => ({
            ...d,
            date: new Date(d.date * 1000),
          })),
        },
      };
    default:
      return model;
  }
}

function createDispatch(dispatch) {
  return (msg) => dispatch({ type: "TimelineMsg", data: msg });
}

async function getData(dispatch, station) {
  const resp = await fetch(`/timeline?station=${station}`);
  const data = await resp.json();
  dispatch({ type: "GotData", data: data });
}

/********/
/* view */
/********/

export function initView(dispatch) {
  dispatch = createDispatch(dispatch);
  document.querySelector("body main").appendChild(
    create("section", { id: "timeline" }, [
      create("svg", {
        viewBox: "0 0 1000 500",
      }),
    ]),
  );
}

export async function view(model, dispatch) {
  dispatch = createDispatch(dispatch);

  if (model.data) {
    timelineView(model);
  }
}

function timelineView(model, dispatch) {
  const quality = model.data.quality;
  const svgNode = document.querySelector("#timeline svg");
  const svg = d3.select(svgNode);

  const width = parseInt(svgNode.getAttribute("viewBox").split(" ")[2]);
  const height = parseInt(svgNode.getAttribute("viewBox").split(" ")[3]);
  const margin = { t: 20, r: 20, b: 30, l: 40 };

  const x = d3
    .scaleUtc()
    .range([margin.l, width - margin.r])
    .domain(d3.extent(quality, (d) => d.date));
  const y = d3
    .scaleLinear()
    .range([height - margin.b, margin.t])
    .domain([
      d3.min(quality, (d) => d[model.currentFeature]),
      d3.max(quality, (d) => d[model.currentFeature]),
    ]);

  svg
    .append("g")
    .attr("transform", `translate(0, ${height - margin.b})`)
    .style("font-size", "15px")
    .call(d3.axisBottom(x));

  svg
    .append("g")
    .attr("transform", `translate(${margin.l}, 0)`)
    .style("font-size", "15px")
    .call(d3.axisLeft(y));
}
