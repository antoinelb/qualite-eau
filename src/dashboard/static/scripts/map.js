import { create } from "./utils.js";

import * as d3 from "https://cdn.jsdelivr.net/npm/d3@7/+esm";
import "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js";

/*********/
/* model */
/*********/

export const model = {
  loading: true,
  map: null,
  data: null,
  currentStation: null,
};

export const initialMsg = {
  type: "MapMsg",
  data: { type: "CreateMap" },
};

/**********/
/* update */
/**********/

export async function update(model, msg, dispatch) {
  dispatch = createDispatch(dispatch);
  switch (msg.type) {
    case "UpdateCurrentStation":
      return { ...model, currentStation: msg.data };
    case "CreateMap":
      createMap(dispatch);
      return { ...model, loading: true };
    case "CreatedMap":
      dispatch({ type: "GetData", data: null });
      return { ...model, loading: false, map: msg.data };
    case "GetData":
      getData(dispatch);
      return { ...model, loading: true };
    case "GotData":
      return { ...model, loading: false, data: msg.data };
    default:
      return model;
  }
}

function createDispatch(dispatch) {
  return (msg) => dispatch({ type: "MapMsg", data: msg });
}

async function createMap(dispatch) {
  await new Promise((resolve) => setTimeout(resolve, 100));
  const map = L.map(document.getElementById("map__map"));
  dispatch({ type: "CreatedMap", data: map });
}

async function getData(dispatch) {
  const resp = await fetch("/data/map");
  const data = await resp.json();
  dispatch({ type: "GotData", data: data });
}

/********/
/* view */
/********/

export async function view(model, dispatch) {
  const globalDispatch = dispatch;
  dispatch = createDispatch(dispatch);

  if (model.loading) {
    document.querySelector("#map > svg").removeAttribute("hidden");
    document.getElementById("map__map").setAttribute("hidden", true);
  } else {
    document.querySelector("#map > svg").setAttribute("hidden", true);
    document.getElementById("map__map").removeAttribute("hidden");
  }

  if (model.map) {
    initMapView(model.map);
  }
  if (model.map && model.data) {
    mapView(model, globalDispatch);
  }
}

export function initView(dispatch) {
  dispatch = createDispatch(dispatch);
  document
    .querySelector("body main")
    .appendChild(
      create("section", { id: "map" }, [
        create("div", { id: "map__map", hidden: true }),
        create("svg", { class: "loading icon" }, [
          create("use", { href: "#icon-loader" }),
        ]),
      ]),
    );
}

function initMapView(map) {
  if (Object.keys(map._layers).length == 0) {
    map.setView([47, -71], 6);
    L.tileLayer(
      "https://{s}.basemaps.cartocdn.com/dark_nolabels/{z}/{x}/{y}{r}.png",
      {
        minZoom: 0,
        attribution:
          '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>',
        subdomains: "abcd",
        maxZoom: 20,
      },
    ).addTo(map);
  }
}

function mapView(model, dispatch) {
  d3.select(model.map.getPanes().overlayPane)
    .selectAll("div")
    .data(model.data)
    .join(
      (enter) =>
        enter
          .append("div")
          .attr("class", (d) =>
            d.station == model.currentStation
              ? "map__marker map__marker--current"
              : "map__marker",
          )
          .style(
            "transform",
            (d) =>
              `translate(${model.map.latLngToLayerPoint([d.lat, d.long]).x}px, ${model.map.latLngToLayerPoint([d.lat, d.long]).y}px)`,
          )
          .style("width", (d) =>
            d.station == model.currentStation
              ? `${10 + (model.map._zoom - 6) * 2}px`
              : `${5 + (model.map._zoom - 6) * 2}px`,
          )
          .style("height", (d) =>
            d.station == model.currentStation
              ? `${10 + (model.map._zoom - 6) * 2}px`
              : `${5 + (model.map._zoom - 6) * 2}px`,
          )
          .on("click", (event) => {
            dispatch({
              type: "UpdateCurrentStation",
              data: event.target.__data__.station,
            });
          }),
      (update) =>
        update
          .attr("class", (d) =>
            d.station == model.currentStation
              ? "map__marker map__marker--current"
              : "map__marker",
          )
          .style("width", (d) =>
            d.station == model.currentStation
              ? `${10 + (model.map._zoom - 6) * 2}px`
              : `${5 + (model.map._zoom - 6) * 2}px`,
          )
          .style("height", (d) =>
            d.station == model.currentStation
              ? `${10 + (model.map._zoom - 6) * 2}px`
              : `${5 + (model.map._zoom - 6) * 2}px`,
          ),
    );

  function updateLocation() {
    d3.selectAll(".map__marker")
      .style(
        "transform",
        (d) =>
          `translate(${model.map.latLngToLayerPoint([d.lat, d.long]).x}px, ${model.map.latLngToLayerPoint([d.lat, d.long]).y}px)`,
      )
      .style("width", `${5 + (model.map._zoom - 6) * 2}px`)
      .style("height", `${5 + (model.map._zoom - 6) * 2}px`);
  }

  model.map.on("moveend", updateLocation);
}
