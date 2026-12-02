"use client";

import createPlotlyComponent from "react-plotly.js/factory";
import Plotly from "plotly.js-dist-min";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const Plot = createPlotlyComponent(Plotly as any);

export interface Figure {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  data: any[];
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  layout: any;
}

export default function PlotlyInner({ figure }: { figure: Figure }) {
  return (
    <Plot
      data={figure.data}
      layout={{
        ...figure.layout,
        paper_bgcolor: "transparent",
        plot_bgcolor: "transparent",
        font: { color: "#94a0bd" },
        margin: { l: 48, r: 16, t: 24, b: 40 },
        autosize: true,
      }}
      config={{ displayModeBar: false, responsive: true }}
      style={{ width: "100%", height: "320px" }}
      useResizeHandler
    />
  );
}
