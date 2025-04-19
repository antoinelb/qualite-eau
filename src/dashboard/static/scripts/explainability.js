import { create, clear } from "./utils.js";

/*********/
/* model */
/*********/

export const model = {
  loading: true,
  preventEscape: false,
  data: null,
  currentModel: null,
  currentLabel: "ss (mg/l)",
};

export const initialMsg = {
  type: "ExplainabilityMsg",
  data: { type: "GetData" },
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
      return model;
    case "GetData":
      getData(dispatch);
      return { ...model, loading: true };
    case "GotData":
      return {
        ...model,
        loading: false,
        currentModel: model.currentModel
          ? model.currentModel
          : msg.data[0].config,
        data: msg.data,
      };
    case "OpenLabelSelection":
      return { ...model, labelSelectionOpen: true };
    case "CloseLabelSelection":
      return { ...model, labelSelectionOpen: false };
    case "OpenModelSelection":
      return { ...model, modelSelectionOpen: true };
    case "CloseModelSelection":
      return { ...model, modelSelectionOpen: false };
    case "ChangeModel":
      return { ...model, currentModel: msg.data, modelSelectionOpen: false };
    case "ChangeLabel":
      return { ...model, currentLabel: msg.data, labelSelectionOpen: false };
    default:
      return model;
  }
}

function createDispatch(dispatch) {
  return (msg) => dispatch({ type: "ExplainabilityMsg", data: msg });
}

async function getData(dispatch) {
  const resp = await fetch("/models/explainability");
  const data = await resp.json();
  dispatch({ type: "GotData", data: data });
}

/********/
/* view */
/********/

export function initView(dispatch) {
  dispatch = createDispatch(dispatch);
  document.querySelector("body main").appendChild(
    create("section", { id: "explainability" }, [
      create("svg", { class: "loading icon" }, [
        create("use", { href: "#icon-loader" }),
      ]),
      create(
        "button",
        { id: "explainability__model", hidden: true },
        [],
        [
          {
            event: "click",
            fct: () => {
              dispatch({ type: "OpenModelSelection" });
            },
          },
        ],
      ),
      create("div", { id: "explainability__models", hidden: true }, [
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
                dispatch({ type: "CloseModelSelection" });
              },
            },
          ],
        ),
        create("h2", {}, ["Modèle"]),
        create("div"),
      ]),
      create(
        "button",
        { id: "explainability__label", hidden: true },
        ["ss (mg/l)"],
        [
          {
            event: "click",
            fct: () => {
              dispatch({ type: "OpenLabelSelection" });
            },
          },
        ],
      ),
      create("div", { id: "explainability__labels", hidden: true }, [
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
                dispatch({ type: "CloseLabelSelection" });
              },
            },
          ],
        ),
        create("h2", {}, ["Variable prédite"]),
        create("div"),
      ]),
      create("svg", {
        id: "explainability__shap",
        viewBox: "0 0 1000 500",
      }),
    ]),
  );
}

export async function view(model, dispatch) {
  dispatch = createDispatch(dispatch);

  if (model.loading) {
    document
      .querySelector("#explainability > .loading")
      .removeAttribute("hidden");
  } else {
    document
      .querySelector("#explainability > .loading")
      .setAttribute("hidden", true);
  }

  console.log(model);

  if (model.data) {
    modelsView(model, dispatch);
    labelsView(model, dispatch);
    shapView(model, dispatch);
  }
}

function modelsView(model, dispatch) {
  const button = document.getElementById("explainability__model");
  const container = document.getElementById("explainability__models");
  const div = container.querySelector("#explainability__models div");
  clear(div);
  if (model.modelSelectionOpen) {
    container.removeAttribute("hidden");
  } else {
    container.setAttribute("hidden", true);
  }
  if (model.data) {
    button.removeAttribute("hidden");
    const current = model.data.filter(
      (row) => row.config == model.currentModel,
    )[0];
    button.textContent = `${current.config} (${current.model})`;

    model.data.forEach((row) =>
      div.appendChild(
        create(
          "button",
          { class: row.config == model.currentModel ? "selected" : "" },
          [`${row.config} (${row.model})`],
          [
            {
              event: "click",
              fct: () => {
                dispatch({ type: "ChangeModel", data: row.config });
              },
            },
          ],
        ),
      ),
    );
  }
}

function labelsView(model, dispatch) {
  const button = document.getElementById("explainability__label");
  const container = document.getElementById("explainability__labels");
  const div = container.querySelector("#explainability__labels div");
  clear(div);
  if (model.labelSelectionOpen) {
    container.removeAttribute("hidden");
  } else {
    container.setAttribute("hidden", true);
  }
  if (model.data) {
    button.removeAttribute("hidden");
    button.textContent = model.currentLabel;
    const current = model.data.filter(
      (row) => row.config == model.currentModel,
    )[0];
    const labels = Object.keys(current.importance[0])
      .filter((c) => c.endsWith("_importance"))
      .map((c) => c.replace("_importance", ""));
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

function shapView(model, dispatch) {
  const current = model.data.filter(
    (row) => row.config == model.currentModel,
  )[0];
  let data = current.importance
    .map((row) => ({
      feature: row.feature,
      importance: row[`${model.currentLabel}_importance`],
      value: row[`${model.currentLabel}_value`],
    }))
    .filter((row) => row.importance != 0);

  const features = [...new Set(data.map((row) => row.feature))]
    .map((feature) => ({
      feature: feature,
      importance: data
        .filter((row) => row.feature == feature)
        .reduce((a, b) => a + Math.abs(b.importance), 0),
    }))
    .sort((a, b) => a.importance < b.importance)
    .slice(0, 10)
    .map((f) => f.feature)
    .reverse();
  data = data.filter((d) => features.includes(d.feature));

  const svgNode = document.getElementById("explainability__shap");
  const svg = d3.select(svgNode);
  svg.selectAll("*").remove();

  const width = parseInt(svgNode.getAttribute("viewBox").split(" ")[2]);
  const height = parseInt(svgNode.getAttribute("viewBox").split(" ")[3]);
  const margin = { t: 50, r: 20, b: 20, l: 300 };

  const x = d3
    .scaleLinear()
    .range([margin.l, width - margin.r])
    .domain(d3.extent(data, (d) => d.importance));
  const y = d3
    .scaleBand()
    .range([height - margin.b, margin.t])
    .domain(features);
  const colour = d3
    .scaleSequential(d3.interpolate("blue", "red"))
    .domain(d3.extent(data, (d) => d.value));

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

  svg
    .append("g")
    .selectAll("circle")
    .data(data)
    .enter()
    .append("circle")
    .attr("cx", (d) => x(d.importance))
    .attr(
      "cy",
      (d) => y(d.feature) + y.bandwidth() / 2 + Math.random() * 10 - 5,
    )
    .attr("r", 3)
    .style("fill", (d) => colour(d.value));

  // svg
  //   .append("path")
  //   .attr("fill", "none")
  //   .attr("stroke", "mediumorchid")
  //   .attr("stroke-width", 1)
  //   .attr("d", lineLeft(data));

  // if (model.currentFeatureRight) {
  //   svg
  //     .append("path")
  //     .attr("fill", "none")
  //     .attr("stroke", "steelblue")
  //     .attr("stroke-width", 1)
  //     .attr("d", lineRight(data));
  // }
}
