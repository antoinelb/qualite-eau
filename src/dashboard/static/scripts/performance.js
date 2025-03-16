import { create, clear } from "./utils.js";

/*********/
/* model */
/*********/

export const model = {
  loading: true,
  preventEscape: false,
  data: null,
  currentStation: null,
};

export const initialMsg = null;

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
      return model;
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
        data: msg.data,
      };
    default:
      return model;
  }
}

function createDispatch(dispatch) {
  return (msg) => dispatch({ type: "PerformanceMsg", data: msg });
}

async function getData(dispatch, station) {
  const resp = await fetch(`/models/performance?station=${station}`);
  const data = await resp.json();
  dispatch({ type: "GotData", data: data });
}

/********/
/* view */
/********/

export function initView(dispatch) {
  dispatch = createDispatch(dispatch);
  document
    .querySelector("body main")
    .appendChild(
      create("section", { id: "performance" }, [
        create("svg", { class: "loading icon" }, [
          create("use", { href: "#icon-loader" }),
        ]),
        create("table", { hidden: true }, [
          create("thead", {}, [
            create("tr", {}, [
              create("th", {}, ["Modèle"]),
              create("th", {}, ["RMSE global"]),
              create("th", {}, [
                "RMSE de la station",
                create("span", { id: "performance__station" }),
              ]),
            ]),
          ]),
          create("tbody"),
        ]),
      ]),
    );
}

export async function view(model, dispatch) {
  dispatch = createDispatch(dispatch);

  if (model.loading) {
    document.querySelector("#performance > .loading").removeAttribute("hidden");
    document.querySelector("#performance > table").setAttribute("hidden", true);
  } else {
    document
      .querySelector("#performance > .loading")
      .setAttribute("hidden", true);
    document.querySelector("#performance > table").removeAttribute("hidden");
  }

  tableView(model, dispatch);
}

function tableView(model, dispatch) {
  const table = document.querySelector("#performance table");
  const body = table.querySelector("tbody");

  document.getElementById("performance__station").textContent =
    model.currentStation;

  console.log(model);
  clear(body);
  if (model.data) {
    model.data
      .sort((a, b) => a.rmse < b.rmse)
      .forEach((row) => {
        body.appendChild(
          create("tr", {}, [
            create("td", {}, [row.model]),
            create("td", {}, [row.rmse]),
            create("td", {}, [row.station_rmse]),
          ]),
        );
      });
  }
}
