import { create, range, checkEscape, clear } from "./utils.js";

import * as d3 from "https://cdn.jsdelivr.net/npm/d3@7/+esm";

/*********/
/* model */
/*********/

export const model = {
  loading: false,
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

  if (model.data) {
    timelineView(model, dispatch);
    featureSelectionView(model, dispatch);
  }
}

function timelineView(model, dispatch) {
  const quality = model.data.quality.sort((a, b) => a.date > b.date);
  const svgNode = document.querySelector("#timeline svg");
  const svg = d3.select(svgNode);
  svg.selectAll("*").remove();

  const width = parseInt(svgNode.getAttribute("viewBox").split(" ")[2]);
  const height = parseInt(svgNode.getAttribute("viewBox").split(" ")[3]);
  const margin = { t: 20, r: 20, b: 30, l: 60 };

  const x = d3
    .scaleUtc()
    .range([margin.l, width - margin.r])
    .domain(d3.extent(quality, (d) => d.date));
  const yLeft = d3
    .scaleLinear()
    .range([height - margin.b, margin.t])
    .domain([
      d3.min(quality, (d) => d[model.currentFeatureLeft]),
      d3.max(quality, (d) => d[model.currentFeatureLeft]),
    ]);
  const yRight = model.currentFeatureRight
    ? d3
        .scaleLinear()
        .range([height - margin.b, margin.t])
        .domain([
          d3.min(quality, (d) => d[model.currentFeatureRight]),
          d3.max(quality, (d) => d[model.currentFeatureRight]),
        ])
    : null;

  const lineLeft = d3
    .line()
    .defined((d) => d[model.currentFeatureLeft] !== null)
    .x((d) => x(d.date))
    .y((d) => yLeft(d[model.currentFeatureLeft]));

  const lineRight = model.currentFeatureRight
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

  if (model.currentFeatureRight) {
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
    .attr("d", lineLeft(quality));

  if (model.currentFeatureRight) {
    svg
      .append("path")
      .attr("fill", "none")
      .attr("stroke", "steelblue")
      .attr("stroke-width", 1)
      .attr("d", lineRight(quality));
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
          "date",
          "heure",
          "lat",
          "long",
          "no_station",
          "nom_cours_eau",
        ].includes(f),
    )
    .sort((a, b) => a > b);
  fillFeaturesView(qualityFeatures, qualityDiv, model, dispatch);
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
