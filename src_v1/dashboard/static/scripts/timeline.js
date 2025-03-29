import { create, checkEscape, clear } from "./utils.js";

import * as d3 from "https://cdn.jsdelivr.net/npm/d3@7/+esm";

/*********/
/* model */
/*********/

export const model = {
  loading: true,
  preventEscape: false,
  data: null,
  currentStation: null,
  currentFeatureLeft: "ss (mg/l)",
  currentFeatureRight: null,
  featureSelectionOpen: null,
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
    case "SetPreventEscape":
      if (!model.preventEscape) {
        setTimeout(() => dispatch({ type: "UnsetPreventEscape" }), 100);
      }
      return { ...model, preventEscape: true };
    case "UnsetPreventEscape":
      return { ...model, preventEscape: false };
    case "CheckEscape":
      if (checkEscape(model, msg.data, dispatch)) {
        dispatch({ type: "CloseSelection" });
        setTimeout(() => dispatch({ type: "UnsetPreventEscape" }), 100);
        return { ...model, preventEscape: true };
      } else {
        return model;
      }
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
          flow: msg.data.flow.map((d) => ({
            ...d,
            date: new Date(d.date * 1000),
          })),
          weather: msg.data.weather.map((d) => ({
            ...d,
            date: new Date(d.date * 1000),
          })),
        },
      };
    case "OpenSelection":
      return { ...model, featureSelectionOpen: msg.data };
    case "CloseSelection":
      return { ...model, featureSelectionOpen: null };
    case "UpdateSelected":
      if (msg.data.which == "left") {
        return {
          ...model,
          currentFeatureLeft: msg.data.feature,
          featureSelectionOpen: null,
        };
      } else {
        return {
          ...model,
          currentFeatureRight: msg.data.feature,
          featureSelectionOpen: null,
        };
      }
    default:
      return model;
  }
}

function createDispatch(dispatch) {
  return (msg) => dispatch({ type: "TimelineMsg", data: msg });
}

async function getData(dispatch, station) {
  const resp = await fetch(`/data/timeline?station=${station}`);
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
      create("svg", { class: "loading icon" }, [
        create("use", { href: "#icon-loader" }),
      ]),
      create("svg", {
        id: "timeline__timeline",
        viewBox: "0 0 1000 500",
      }),
      create(
        "div",
        { id: "timeline__selector", class: "form__bg", hidden: true },
        [
          create("form", {}, [
            create("h2"),
            create("h3", {}, ["Qualité"]),
            create("div", { id: "timeline__selector__quality" }),
            create("h3", {}, ["Débit"]),
            create("div", { id: "timeline__selector__flow" }),
            create("h3", {}, ["Météo"]),
            create("div", { id: "timeline__selector__weather" }),
            create(
              "button",
              { class: "exit", type: "button" },
              [
                create("svg", { class: "icon" }, [
                  create("use", { href: "#icon-x" }),
                ]),
              ],
              [
                {
                  event: "click",
                  fct: () => {
                    dispatch({ type: "CloseSelection" });
                  },
                },
              ],
            ),
          ]),
        ],
        [
          {
            event: "click",
            fct: (event) => dispatch({ type: "CheckEscape", data: event }),
          },
        ],
      ),
    ]),
  );
}

export async function view(model, dispatch) {
  dispatch = createDispatch(dispatch);

  if (model.loading) {
    document.querySelector("#timeline > .loading").removeAttribute("hidden");
    document.getElementById("timeline__timeline").setAttribute("hidden", true);
  } else {
    document.querySelector("#timeline > .loading").setAttribute("hidden", true);
    document.getElementById("timeline__timeline").removeAttribute("hidden");
  }

  if (model.data) {
    timelineView(model, dispatch);
    featureSelectionView(model, dispatch);
  }
}

function timelineView(model, dispatch) {
  const quality = model.data.quality.sort((a, b) => a.date > b.date);
  const flow = model.data.flow.sort((a, b) => a.date > b.date);
  const weather = model.data.weather.sort((a, b) => a.date > b.date);
  const svgNode = document.getElementById("timeline__timeline");
  const svg = d3.select(svgNode);
  svg.selectAll("*").remove();

  const width = parseInt(svgNode.getAttribute("viewBox").split(" ")[2]);
  const height = parseInt(svgNode.getAttribute("viewBox").split(" ")[3]);
  const margin = { t: 20, r: 100, b: 30, l: 100 };

  const dataLeft =
    model.currentFeatureLeft in flow[0]
      ? flow
      : model.currentFeatureLeft in weather[0]
        ? weather
        : quality;
  const dataRight =
    model.currentFeatureRight === null
      ? null
      : model.currentFeatureRight in flow[0]
        ? flow
        : model.currentFeatureRight in weather[0]
          ? weather
          : quality;

  const x = d3
    .scaleUtc()
    .range([margin.l, width - margin.r])
    .domain(
      d3.extent(
        dataRight ? [...dataLeft, ...dataRight] : dataLeft,
        (d) => d.date,
      ),
    );
  const yLeft = d3
    .scaleLinear()
    .range([height - margin.b, margin.t])
    .domain([
      d3.min(dataLeft, (d) => d[model.currentFeatureLeft]),
      d3.max(dataLeft, (d) => d[model.currentFeatureLeft]),
    ]);
  const yRight = dataRight
    ? d3
        .scaleLinear()
        .range([height - margin.b, margin.t])
        .domain([
          d3.min(dataRight, (d) => d[model.currentFeatureRight]),
          d3.max(dataRight, (d) => d[model.currentFeatureRight]),
        ])
    : null;

  const lineLeft = d3
    .line()
    .defined((d) => d[model.currentFeatureLeft] !== null)
    .x((d) => x(d.date))
    .y((d) => yLeft(d[model.currentFeatureLeft]));

  const lineRight = dataRight
    ? d3
        .line()
        .defined((d) => d[model.currentFeatureRight] !== null)
        .x((d) => x(d.date))
        .y((d) => yRight(d[model.currentFeatureRight]))
    : null;

  svg
    .append("g")
    .attr("transform", `translate(0, ${height - margin.b})`)
    .style("font-size", "15px")
    .call(d3.axisBottom(x));

  svg
    .append("g")
    .attr("transform", `translate(${margin.l}, 0)`)
    .style("font-size", "15px")
    .call(d3.axisLeft(yLeft))
    .call((g) =>
      g
        .append("text")
        .attr("x", -50)
        .attr("y", (height - margin.t) / 2)
        .attr("fill", "mediumorchid")
        .attr("text-anchor", "middle")
        .attr("font-weight", "bold")
        .attr("font-size", 30)
        .attr("transform", `rotate(-90, -50, ${(height - margin.t) / 2})`)
        .attr("cursor", "pointer")
        .text(model.currentFeatureLeft)
        .on("click", (event) => {
          dispatch({
            type: "OpenSelection",
            data: "left",
          });
        }),
    );

  if (dataRight) {
    svg
      .append("g")
      .attr("transform", `translate(${width - margin.r}, 0)`)
      .style("font-size", "15px")
      .call(d3.axisRight(yRight))
      .call((g) =>
        g
          .append("text")
          .attr("x", 50)
          .attr("y", (height - margin.t) / 2)
          .attr("fill", "steelblue")
          .attr("text-anchor", "middle")
          .attr("font-weight", "bold")
          .attr("font-size", 30)
          .attr("transform", `rotate(90, 50, ${(height - margin.t) / 2})`)
          .attr("cursor", "pointer")
          .text(model.currentFeatureRight)
          .on("click", (event) => {
            dispatch({
              type: "OpenSelection",
              data: "right",
            });
          }),
      );
  } else {
    svg
      .append("text")
      .attr("x", width - margin.r + 50)
      .attr("y", (height - margin.t) / 2)
      .attr("text-anchor", "middle")
      .attr("font-weight", "bold")
      .attr("fill", "currentColor")
      .attr("font-size", 50)
      .attr("cursor", "pointer")
      .text("+")
      .on("click", (event) => {
        dispatch({
          type: "OpenSelection",
          data: "right",
        });
      });
  }

  svg
    .append("path")
    .attr("fill", "none")
    .attr("stroke", "mediumorchid")
    .attr("stroke-width", 1)
    .attr("d", lineLeft(dataLeft));

  if (dataRight) {
    svg
      .append("path")
      .attr("fill", "none")
      .attr("stroke", "steelblue")
      .attr("stroke-width", 1)
      .attr("d", lineRight(dataRight));
  }
}

function featureSelectionView(model, dispatch) {
  const form = document.getElementById("timeline__selector");
  if (model.featureSelectionOpen) {
    form.removeAttribute("hidden");
  } else {
    form.setAttribute("hidden", true);
  }
  const qualityDiv = document.getElementById("timeline__selector__quality");
  const flowDiv = document.getElementById("timeline__selector__flow");
  const weatherDiv = document.getElementById("timeline__selector__weather");

  if (model.featureSelectionOpen == "left") {
    form.querySelector("h2").textContent = "Variable sur l'axe y de gauche";
  } else if (model.featureSelectionOpen == "right") {
    form.querySelector("h2").textContent = "Variable sur l'axe y de droite";
  }

  const qualityFeatures = Object.keys(model.data.quality[0])
    .filter(
      (f) =>
        ![
          "station_id",
          "nom_cours_eau",
          "date",
          "heure",
          "lat",
          "long",
        ].includes(f),
    )
    .sort((a, b) => a > b);
  fillFeaturesView(qualityFeatures, qualityDiv, model, dispatch);

  const flowFeatures = Object.keys(model.data.flow[0])
    .filter(
      (f) => !["station_id", "flow_id", "date", "bassin_versant"].includes(f),
    )
    .sort((a, b) => a > b);
  fillFeaturesView(flowFeatures, flowDiv, model, dispatch);

  const weatherFeatures = Object.keys(model.data.weather[0])
    .filter((f) => !["station_id", "date"].includes(f))
    .sort((a, b) => a > b);
  fillFeaturesView(weatherFeatures, weatherDiv, model, dispatch);
}

function fillFeaturesView(features, div, model, dispatch) {
  clear(div);
  features.forEach((feature) => {
    div.appendChild(
      create(
        "button",
        {
          type: "button",
          class:
            feature == model.currentFeatureLeft
              ? "timeline__selector--selected-left"
              : feature == model.currentFeatureRight
                ? "timeline__selector--selected-right"
                : "",
        },
        [feature],
        [
          {
            event: "click",
            fct: (event) => {
              if (
                feature != model.currentFeatureLeft &&
                feature != model.currentFeatureRight
              ) {
                dispatch({
                  type: "UpdateSelected",
                  data: {
                    feature: event.target.textContent,
                    which: model.featureSelectionOpen,
                  },
                });
              }
            },
          },
        ],
      ),
    );
  });
}
