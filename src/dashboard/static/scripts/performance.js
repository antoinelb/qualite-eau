import { create, clear, round } from "./utils.js";

/*********/
/* model */
/*********/

export const model = {
  loading: true,
  preventEscape: false,
  data: null,
  currentStation: null,
  currentLabel: "ss (mg/l)",
  labelSelectionOpen: false,
};

export const initialMsg = { type: "PerformanceMsg", data: { type: "GetData" } };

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
      return { ...model, currentStation: msg.data };
    case "GetData":
      getData(dispatch);
      return { ...model, loading: true };
    case "GotData":
      return {
        ...model,
        loading: false,
        data: msg.data,
      };
    case "OpenSelection":
      return { ...model, labelSelectionOpen: true };
    case "CloseSelection":
      return { ...model, labelSelectionOpen: false };
    case "ChangeLabel":
      return { ...model, currentLabel: msg.data, labelSelectionOpen: false };
    default:
      return model;
  }
}

function createDispatch(dispatch) {
  return (msg) => dispatch({ type: "PerformanceMsg", data: msg });
}

async function getData(dispatch) {
  const resp = await fetch("/models/performance");
  const data = await resp.json();
  dispatch({ type: "GotData", data: data });
}

/********/
/* view */
/********/

export function initView(dispatch) {
  dispatch = createDispatch(dispatch);
  document.querySelector("body main").appendChild(
    create("section", { id: "performance" }, [
      create("svg", { class: "loading icon" }, [
        create("use", { href: "#icon-loader" }),
      ]),
      create(
        "button",
        { id: "performance__label" },
        ["ss (mg/l)"],
        [
          {
            event: "click",
            fct: () => {
              dispatch({ type: "OpenSelection" });
            },
          },
        ],
      ),
      create("div", { id: "performance__labels", hidden: true }, [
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
        create("h2", {}, ["Variable prédite"]),
        create("div"),
      ]),
      create("table", { hidden: true }, [
        create("thead", {}, [
          create("tr", {}, [
            create("th", {}, ["Configuration"]),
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

  labelsView(model, dispatch);
  tableView(model, dispatch);
}

function labelsView(model, dispatch) {
  const button = document.getElementById("performance__label");
  const container = document.getElementById("performance__labels");
  const div = container.querySelector("#performance__labels div");
  clear(div);
  if (model.labelSelectionOpen) {
    container.removeAttribute("hidden");
  } else {
    container.setAttribute("hidden", true);
  }
  if (model.data) {
    button.textContent = model.currentLabel;
    const labels = [...new Set(model.data[0].global.map((row) => row.feature))];
    labels.forEach((label) =>
      div.appendChild(
        create(
          "button",
          { class: label == model.currentLabel ? "selected" : "" },
          [label],

          [
            {
              event: "click",
              fct: () => {
                dispatch({ type: "ChangeLabel", data: label });
              },
            },
          ],
        ),
      ),
    );
  }
}

function tableView(model, dispatch) {
  const table = document.querySelector("#performance table");
  const body = table.querySelector("tbody");

  document.getElementById("performance__station").textContent =
    model.currentStation;

  clear(body);
  if (model.data) {
    model.data.forEach((row) => {
      body.appendChild(
        create("tr", {}, [
          create("td", {}, [row.config]),
          create("td", {}, [row.model.replace("_", " ")]),
          create("td", {}, [
            round(
              row.global.filter(
                (label) =>
                  (label.feature == model.currentLabel) & !label.normalised,
              )[0].rmse,
              2,
            ),
          ]),
          create("td", {}, [
            round(
              row.by.station.filter(
                (label) =>
                  (label.station == model.currentStation) &
                  (label.feature == model.currentLabel) &
                  !label.normalised,
              )[0].rmse,
              2,
            ),
          ]),
        ]),
      );
    });
  }
}
