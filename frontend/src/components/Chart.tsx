import { useEffect, useRef } from "react";
import { BarChart, LineChart, PieChart } from "echarts/charts";
import {
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  MarkLineComponent,
  TitleComponent,
  TooltipComponent,
} from "echarts/components";
import * as echarts from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { useDarkMode } from "../hooks";

echarts.use([
  BarChart,
  LineChart,
  PieChart,
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  MarkLineComponent,
  TitleComponent,
  TooltipComponent,
  CanvasRenderer,
]);

const DARK_TEXT = "#c9d1e0";
const DARK_LINE = "#3a4459";
const darkAxis = {
  axisLabel: { color: DARK_TEXT },
  axisLine: { lineStyle: { color: DARK_LINE } },
  splitLine: { lineStyle: { color: "#2b3447" } },
};

echarts.registerTheme("appgastos-dark", {
  darkMode: true,
  backgroundColor: "transparent",
  textStyle: { color: DARK_TEXT },
  categoryAxis: darkAxis,
  valueAxis: darkAxis,
  legend: {
    textStyle: { color: DARK_TEXT },
    inactiveColor: "#5b657a",
    pageTextStyle: { color: DARK_TEXT },
    pageIconColor: DARK_TEXT,
    pageIconInactiveColor: DARK_LINE,
  },
  tooltip: { backgroundColor: "#232c40", borderColor: DARK_LINE, textStyle: { color: "#e6eaf2" } },
  pie: { label: { color: DARK_TEXT } },
  markLine: { label: { color: DARK_TEXT } },
  dataZoom: { textStyle: { color: DARK_TEXT }, borderColor: DARK_LINE },
});

export type ChartOption = echarts.EChartsCoreOption;

export interface ChartClick {
  seriesIndex: number;
  dataIndex: number;
  data: unknown;
}

interface Props {
  option: ChartOption;
  height?: number;
  onClick?: (click: ChartClick) => void;
}

/** Envoltorio mínimo de ECharts para React, con redimensionado automático y tema oscuro. */
export default function Chart({ option, height = 320, onClick }: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const chart = useRef<echarts.ECharts | null>(null);
  const clickHandler = useRef(onClick);
  clickHandler.current = onClick;
  const dark = useDarkMode();

  useEffect(() => {
    if (!ref.current) return;
    chart.current = echarts.init(ref.current, dark ? "appgastos-dark" : undefined);
    chart.current.on("click", (event) => clickHandler.current?.(event as unknown as ChartClick));
    const observer = new ResizeObserver(() => chart.current?.resize());
    observer.observe(ref.current);
    return () => {
      observer.disconnect();
      chart.current?.dispose();
      chart.current = null;
    };
  }, [dark]);

  useEffect(() => {
    chart.current?.setOption(option, { notMerge: true });
  }, [option, dark]);

  return <div ref={ref} style={{ width: "100%", height }} />;
}
