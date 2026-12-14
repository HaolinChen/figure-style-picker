import { builtins, type Item, type Library } from "./data";
import type { T } from "./Library";

// The same order is used by the inspector and the full insertable-icon view.
const first = [
  "client-laptop",
  "battery-power",
  "cpu-chip",
  "antenna-wireless",
  "thermometer-hot",
  "database-drum",
  "server-rack",
  "bolt-energy",
  "mobile-phone",
  "link-cable",
  "gear-settings",
];

const compactNames: Record<string, string> = {
  "client-laptop": "Laptop",
  "battery-power": "Battery",
  "cpu-chip": "CPU",
  "antenna-wireless": "Wireless",
  "thermometer-hot": "Temp.",
  "database-drum": "Database",
  "server-rack": "Rack",
  "bolt-energy": "Energy",
  "mobile-phone": "Phone",
  "link-cable": "Cable",
  "gear-settings": "Settings",
};

const names: Record<string, string> = {
  "client-laptop": "电脑",
  "battery-power": "电池",
  "cpu-chip": "芯片",
  "antenna-wireless": "无线",
  "datacenter-building": "数据中心",
  "node-generic": "节点",
  "server-blade-cluster": "刀片服务器",
  "server-rack": "机架",
  "server-tower": "塔式服务器",
  "cpu-core": "处理器核心",
  "dpu-smartnic": "智能网卡",
  "fpga-chip": "FPGA 芯片",
  "gpu-chip-orig": "GPU 芯片",
  "pe-array": "处理单元阵列",
  "tpu-accelerator": "TPU 加速器",
  "database-drum": "数据库",
  "document-file": "文档",
  "embedding-matrix": "嵌入矩阵",
  folder: "文件夹",
  "key-value-pair": "键值对",
  "kv-cache": "键值缓存",
  "log-file-lines": "日志文件",
  "message-bubble": "消息",
  "packet-envelope": "数据包",
  "packet-segments": "分段数据包",
  "table-grid": "表格",
  "tensor-cube": "张量",
  "cache-sram": "静态缓存",
  "dram-dimm": "内存条",
  "hbm-stack": "高带宽内存",
  "hdd-disk": "机械硬盘",
  "memory-controller": "内存控制器",
  "nvme-m2": "固态硬盘 M.2",
  "register-file": "寄存器组",
  "ssd-drive": "固态硬盘",
  "tape-cartridge": "磁带",
  "attention-heads": "注意力头",
  "model-brain": "大脑模型",
  "neural-net-3layer": "神经网络",
  "token-squares": "词元",
  "transformer-block": "Transformer 模块",
  "fabric-mesh": "网状网络",
  "globe-internet": "互联网",
  "link-cable": "线缆",
  "nic-card": "网卡",
  router: "路由器",
  "switch-box": "交换机",
  "attacker-adversary": "攻击者",
  "mobile-phone": "手机",
  "operator-admin": "管理员",
  "user-person-orig": "用户",
  "users-group": "用户组",
  "certificate-badge": "证书",
  key: "密钥",
  padlock: "挂锁",
  "padlock-open": "开锁",
  shield: "盾牌",
  "shield-check": "安全验证",
  "compiler-funnel": "编译器",
  "container-pod": "容器",
  "driver-plug": "驱动程序",
  "kernel-ring": "内核",
  "load-balancer": "负载均衡",
  "lock-mutex": "互斥锁",
  "log-scroll": "日志",
  "process-box": "进程",
  "queue-slots": "队列",
  "scheduler-calendar-clock": "调度器",
  "thread-wavy": "线程",
  "vm-box": "虚拟机",
  "bolt-energy": "电能",
  "chart-bar-mini": "柱状图",
  "check-mark": "勾选",
  clock: "时钟",
  "cross-mark-orig": "叉号",
  "dollar-cost": "成本",
  "flame-hot-path": "热点",
  "gauge-meter": "仪表",
  "gear-settings": "设置",
  "hourglass-timer": "沙漏",
  "info-circle": "信息",
  "magnifier-search": "搜索",
  "refresh-cycle": "刷新",
  "snowflake-cold": "低温",
  "thermometer-hot": "温度计",
  "warning-triangle": "警告",
  Browser: "浏览器",
  Mobile: "手机",
  Inbox: "收件箱",
  Database: "数据库",
  Queue: "队列",
  Tasks: "任务",
  Cloud: "云端",
  Route: "路由",
  Server: "服务器",
  Package: "包裹",
  Document: "文档",
  Clock: "时钟",
};

const aliases: Record<string, string> = {
  "client-laptop": "笔记本 计算机 主机 客户端 host computer pc",
  "battery-power": "供电 电源 电池组 cells",
  "cpu-chip": "微控制器 处理器 单片机 MCU",
  "antenna-wireless": "天线 无线通信 蓝牙 BLE wifi",
  "thermometer-hot": "测温 传感器 温度传感器 temperature sensor",
  "bolt-energy": "闪电 电源 功率",
  "link-cable": "电缆 连线 连接",
  "dram-dimm": "存储器",
  "gear-settings": "齿轮 配置",
};

const categories: Record<string, string> = {
  diagram: "图示",
  custom: "自定义",
  "cloud-infra": "云基础设施",
  compute: "计算",
  data: "数据",
  "memory-storage": "内存与存储",
  ml: "机器学习",
  network: "网络",
  people: "人物",
  security: "安全",
  software: "软件",
  "status-misc": "状态与其他",
  motif: "组合图形",
  hardware: "硬件",
  status: "状态",
  memory: "内存",
  agents: "智能体",
  control: "控制",
  charts: "图表",
  models: "模型",
  shape: "形状",
};

export function categoryName(category: string, t: T) {
  return t(category, categories[category] || category);
}

export function sourceName(source: string, t: T) {
  switch (source) {
    case "built-in":
      return t("Built-in", "内置");
    case "user":
      return t("Own SVG", "自有 SVG");
    case "original":
      return t("FigGenie originals", "FigGenie 原创");
    case "corpus":
      return t("Paper references", "论文参考");
    default:
      return source;
  }
}

export function isInsertable(item: Item) {
  return (
    item.kind === "icon" &&
    ["original", "built-in", "user"].includes(item.provenance)
  );
}

export function iconItems(lib: Library, user: Item[] = []) {
  const icons = lib.connected ? lib.symbols.filter(isInsertable) : [];
  const priority = (item: Item) => {
    const index = first.indexOf(item.name);
    return index < 0 ? first.length : index;
  };
  icons.sort((a, b) => priority(a) - priority(b));
  return [...icons, ...builtins, ...user.filter(isInsertable)];
}

export function itemName(item: Item, t: T) {
  if (item.provenance === "user" || item.provenance === "corpus")
    return item.name;
  const en =
    compactNames[item.name] ||
    item.name.replace(/-orig$/, "").replaceAll("-", " ");
  return t(en, names[item.name] || en);
}

export function matchesItem(item: Item, search: string) {
  const query = search.trim().toLowerCase();
  if (!query) return true;
  return [
    item.id,
    item.name,
    item.category,
    item.kind,
    ...item.tags,
    categories[item.category],
    names[item.name],
    aliases[item.name],
    item.name.replaceAll("-", " "),
  ]
    .join(" ")
    .toLowerCase()
    .includes(query);
}
