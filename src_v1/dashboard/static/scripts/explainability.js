import { create } from "./utils.js";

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
  return (msg) => dispatch({ type: "ExplainabilityMsg", data: msg });
}

async function getData(dispatch, model) {
  const resp = await fetch(`/models/explainability?model=${model}`);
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
      create("section", { id: "explainability" }, [
        create("svg", { class: "loading icon" }, [
          create("use", { href: "#icon-loader" }),
        ]),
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
}
