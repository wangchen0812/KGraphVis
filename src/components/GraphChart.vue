<!-- src/components/GraphChart.vue -->
<template>
  <div ref="chartRef" style="width: 100%; height: 100%;"></div>
</template>

<script setup>
import { ref, onMounted, watch, onUnmounted } from 'vue';
import * as echarts from 'echarts';
import { ElMessage } from 'element-plus'

const props = defineProps({
  graphData: Object,
  styleConfig: Object,
  layoutConfig: Object,
  forceLabelShow: String,
  entityCategoryLabels: '[object Object]',
  edgeTypeLabels: '[object Object]',
});
const emit = defineEmits([
  'legend-select-changed',
  'query-related-nodes',
  'node-select',
  'edge-select',
  'clear-select'
]);


// 定义类别与描述性文本的映射
const categoryLabels = props.entityCategoryLabels;

const chartRef = ref(null);
let myChart = null;

// 默认头像
const defaultPersonAvatar = new URL('../assets/person/default.jpg', import.meta.url).href;

// 获取人物头像(支持重名处理)
function getPersonAvatar(personName, birthPlace = null, birthDate = null) {
  const imageModules = import.meta.glob('../assets/person/images/**/*', { eager: true, as: 'url' });
  
  // 1. 先使用普通 name 查找(默认情况)
  const normalImages = Object.keys(imageModules)
    .filter(path => {
      // 精确匹配：/images/姓名/ 格式，但排除带下划线的扩展名称
      const match = path.match(/\/images\/([^\/]+)\//);
      if (!match) return false;
      const folderName = match[1];
      // 只匹配纯姓名文件夹，不匹配包含下划线的扩展名称
      return folderName === personName;
    })
    .sort()
    .map(path => imageModules[path]);
  
  if (normalImages.length > 0) {
    // console.log(`✅ 使用普通名称找到头像: ${personName}`);
    return normalImages[0];
  }
  
  // 2. 如果普通名称找不到，且提供了出生地和出生日期，尝试使用扩展名称查找(用于重名情况)
  if (birthPlace && birthDate) {
    const extendedName = `${personName}_${birthPlace}_${birthDate}`;
    // console.log(`🔍 尝试扩展名称查找: ${extendedName}`);
    
    // 调试：打印所有包含该人物名字的文件夹
    const allMatchingFolders = Object.keys(imageModules)
      .map(path => {
        const match = path.match(/\/images\/([^\/]+)\//);
        return match ? match[1] : null;
      })
      .filter(folder => folder && folder.includes(personName));
    
    if (allMatchingFolders.length > 0) {
      // console.log(`📁 找到包含"${personName}"的所有文件夹:`, [...new Set(allMatchingFolders)]);
    }
    
    const extendedImages = Object.keys(imageModules)
      .filter(path => path.includes(`/images/${extendedName}/`))
      .sort()
      .map(path => imageModules[path]);
    
    if (extendedImages.length > 0) {
      // console.log(`✅ 使用扩展名称找到重名人物头像: ${extendedName}`);
      return extendedImages[0];
    }
    
    console.warn(`❌ 扩展名称未找到头像: ${extendedName}`);
  }
  
  console.warn(`❌ 未找到人物头像: ${personName}`);
  return null; // 找不到返回 null
}

// 创建带圆形头像的节点图标（Canvas 绘制，保留背景圆圈）
async function createAvatarSymbol(avatarUrl, bgColor, size = 70) {
  return new Promise((resolve) => {
    const canvas = document.createElement('canvas');
    canvas.width = size;
    canvas.height = size;
    const ctx = canvas.getContext('2d');
    
    const centerX = size / 2;
    const centerY = size / 2;
    const outerRadius = size / 2;
    const avatarRadius = size / 2 - 6; // 头像半径略小，留出边框空间
    
    // 1. 绘制外圈背景（保留原有颜色）
    ctx.beginPath();
    ctx.arc(centerX, centerY, outerRadius, 0, Math.PI * 2);
    ctx.fillStyle = bgColor;
    ctx.fill();
    
    // 2. 绘制边框
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.5)';
    ctx.lineWidth = 2;
    ctx.stroke();
    
    // 3. 加载并绘制圆形头像
    const img = new Image();
    img.crossOrigin = 'anonymous';
    
    img.onload = () => {
      // 绘制白色背景圆
      ctx.beginPath();
      ctx.arc(centerX, centerY, avatarRadius, 0, Math.PI * 2);
      ctx.fillStyle = '#ffffff';
      ctx.fill();
      
      // 裁剪为圆形
      ctx.save();
      ctx.beginPath();
      ctx.arc(centerX, centerY, avatarRadius, 0, Math.PI * 2);
      ctx.clip();
      
      // 计算图片的裁剪区域（从中心截取正方形，不改变长宽比）
      const imgWidth = img.width;
      const imgHeight = img.height;
      const minSize = Math.min(imgWidth, imgHeight);
      
      // 从图片中心裁剪正方形区域（靠上截取，保留人物脸部）
      const sourceX = (imgWidth - minSize) / 2;
      const sourceY = Math.max(0, (imgHeight - minSize) / 2 - minSize * 0.1); // 稍微向上偏移，保留脸部
      
      // 绘制头像（使用裁剪后的正方形区域）
      const targetSize = avatarRadius * 2;
      ctx.drawImage(
        img,
        sourceX, sourceY, minSize, minSize, // 源图片的裁剪区域
        centerX - avatarRadius, centerY - avatarRadius, targetSize, targetSize // 目标绘制区域
      );
      ctx.restore();
      
      // 转换为 Base64
      resolve(canvas.toDataURL('image/png'));
    };
    
    img.onerror = () => {
      // 加载失败，返回只有背景圆圈的图标
      resolve(canvas.toDataURL('image/png'));
    };
    
    img.src = avatarUrl;
  });
}

onMounted(() => {
  initChart();
  window.addEventListener('resize', () => myChart?.resize());
});

onUnmounted(() => myChart?.dispose());

function initChart() {
  myChart = echarts.init(chartRef.value, document.body.className.includes('dark') ? 'dark' : null);

  // 初始化事件监听
  myChart.on('finished', () => myChart.on('graphroam', updateLabelVisibility));
  myChart.on('legendselectchanged', (params) => emit('legend-select-changed', params.selected));

  // 添加双击节点事件监听
  myChart.on('dblclick', handleNodeDoubleClick);

  renderChart();

  window.addEventListener('resize', () => myChart?.resize());
  myChart.on('finished', () => myChart.on('graphroam', updateLabelVisibility));
  myChart.on('legendselectchanged', (params) => emit('legend-select-changed', params.selected));
  myChart.on('dragend', (params) => {
    if (params.target) {
      const option = myChart.getOption();
      option.series[0].data[params.dataIndex].fixed = true;
      myChart.setOption(option);
    }
  });



  let clickTimer = null;

  myChart.on('click', (params) => {
    if (clickTimer) clearTimeout(clickTimer);

    // 单击逻辑
    if (params.dataType === 'node') {
      clickTimer = setTimeout(() => {

        emit('node-select', params.data);
          // console.log(`单机了节点: ${nodeData.name}`);
          // console.log(nodeData);
        clickTimer = null;
      }, 250);

    } else if (params.dataType === 'edge') {
      emit('clear-select');
      emit('edge-select', params.data);
    }
    // 250ms 可根据实际体验调整
  });

  myChart.on('dblclick', (params) => {
    if (clickTimer) {
      clearTimeout(clickTimer);
      clickTimer = null;
    }
    // 双击逻辑
    if (params.dataType === 'node' && params.data.fixed) {
      const option = myChart.getOption();
      option.series[0].data[params.dataIndex].fixed = false;
      myChart.setOption(option);
    }
  });

  // 2. 新增底层 ZRender 事件监听，用于处理对【空白区域】的点击
  myChart.getZr().on('click', (event) => {
    // event.target 会在点击到图形元素时有值，点击到空白处时为 undefined
    if (!event.target) {
      // 当 event.target 为 undefined 时，意味着点击在了画布的空白区域
      emit('clear-select');
    }
  });

};


function handleNodeDoubleClick(params) {
  if (params.dataType === 'node') {
    const nodeData = params.data;
    const ID = nodeData.properties.person_id || nodeData.properties.event_id
    console.log(`双击了节点: ${nodeData.name}`);
    console.log(nodeData);

    // 触发查询关联节点的事件
    emit('query-related-nodes', nodeData.name);
  }
}

onUnmounted(() => myChart?.dispose());

watch(() => [props.graphData, 
props.styleConfig, 
props.layoutConfig, 
props.forceLabelShow], renderChart, { deep: true });

watch(() => document.body.className, () => {
  myChart?.dispose();
  myChart = echarts.init(chartRef.value, document.body.className.includes('dark') ? 'dark' : 'light');

  renderChart();
});

function updateLabelVisibility() {
  if (!myChart) return;
  const option = myChart.getOption();
  if (!option || !option.series || !option.series.length) return;
  let showLabel;
  if (props.forceLabelShow === 'on') { showLabel = true; }
  else if (props.forceLabelShow === 'off') { showLabel = false; }
  else { const zoom = option.series[0].zoom; showLabel = zoom > 0.7; }
  myChart.setOption({ series: [{ label: { show: showLabel }, edgeLabel: { show: showLabel } }] });
}

function getTextColor() {
  return getComputedStyle(document.body)
    .getPropertyValue('--text-primary')
    .trim() || '#3c3c58';
}
function getTextShadowColor() {
  return getComputedStyle(document.body)
    .getPropertyValue('--border-color')
    .trim() || '#000';
}

// 在节点上叠加圆形头像
function addAvatarLayer(nodes) {
  // 该函数已废弃，改用 Canvas 绘制复合图标
}


async function renderChart() {
  // 【核心修复】添加防御性编程，确保所有必要数据都已准备好
  if (!myChart || !props.graphData || !props.graphData.nodes || props.graphData.nodes.length === 0 || !props.styleConfig.nodes || Object.keys(props.styleConfig.nodes).length === 0) {
    if (myChart) myChart.clear(); // 如果数据不完整，清空图表
    return;
  }


  const labelColor = getTextColor();          // ← 这次一定拿到 #rrggbb
  const textShadowColor = getTextShadowColor();
  // console.log('【当前主题色】', labelColor);   // 调试用，可删

  // 异步处理节点，为人物节点创建带头像的图标
  const nodes = await Promise.all(props.graphData.nodes.map(async (node) => {
    const style = props.styleConfig.nodes[node.category] || {};
    const labelFormatter = style.labelFormatter || (n => n.name);

    // 基础节点配置
    const nodeConfig = {
      ...node,
      symbolSize: style.size || 35,
      itemStyle: { color: style.color },
      label: {
        formatter: labelFormatter(node),
        color: labelColor,
        textShadowBlur: 2,
        textShadowColor: textShadowColor,
        position: 'inside', // 默认在内部
      }
    };

    // 如果是人物节点，尝试创建带头像的复合图标
    if (node.category === 'Person' || node.category === '子辈' || node.category === '孙辈' && node.name) {
      // 提取出生地和出生日期(用于重名处理)
      const birthPlace = node.properties?.birth_place || null;
      const birthDate = node.properties?.birth_date || null;
      // console.log(`!!!!!处理人物节点: ${node.name}, 出生地: ${birthPlace}, 出生日期: ${birthDate}`);
      
      const avatarUrl = getPersonAvatar(node.name, birthPlace, birthDate);
      if (avatarUrl) {
        try {
          const compositeSymbol = await createAvatarSymbol(avatarUrl, style.color, 70);
          nodeConfig.symbol = `image://${compositeSymbol}`;
          nodeConfig.symbolSize = 60; // 复合图标大小
          // 有头像的节点，标签移到下方，避免遮挡人物脸部
          nodeConfig.label.position = 'bottom';
          nodeConfig.label.distance = 5; // 距离节点的距离
        } catch (error) {
          console.warn(`创建人物 ${node.name} 的头像图标失败，使用默认样式`, error);
          // 保持原有配置，不做修改
        }
      }
    }

    return nodeConfig;
  }));


  // 创建一个 Map 来跟踪节点对之间的边
  const edgeGroups = new Map();

  // 第一次遍历：对边进行分组
  props.graphData.links.forEach(link => {
    const edgePair = `${link.source}-${link.target}`;
    if (!edgeGroups.has(edgePair)) {
      edgeGroups.set(edgePair, []);
    }
    edgeGroups.get(edgePair).push(link);
  });


  const links = props.graphData.links.map(link => {
    const style = props.styleConfig.edges[link.name] || {};
    const labelFormatter = style.labelFormatter || ((l) => l.name);

    // 获取相同源目标节点的所有边
    const edgePair = `${link.source}-${link.target}`;
    const group = edgeGroups.get(edgePair);
    const index = group.indexOf(link);
    const total = group.length;

    // 优化曲度计算
    let curveness = 0;
    if (total > 0) {
      curveness = 0.1 + (index * 0.1);
    }

    return {
      ...link,
      lineStyle: {
        color: style.color,
        width: style.width || 1,
        curveness: curveness,
        opacity: 0.8,
        type: 'solid'
      },
      label: {
        show: true,
        formatter: labelFormatter(link),
        fontSize: 12,
        color: style.color || '#666',
        position: 'middle',
        padding: [4, 8],
        borderRadius: 4,
        distance: 5
      },
      emphasis: {
        lineStyle: {
          width: 3,
          opacity: 1
        },
        label: {
          fontSize: 14,
          backgroundColor: 'rgba(255, 255, 255, 0.9)'
        }
      }
    };
  });

  const categories = Object.keys(props.styleConfig.nodes).map(name => ({
    name: name, // 保持英文
    itemStyle: { color: props.styleConfig.nodes[name].color }
  }));

  // 添加调试输出
  
  console.log('echarts得到的数据props.graphData:', props.graphData);
  console.log('原始 categories:', JSON.parse(JSON.stringify(categories)));
  console.log('映射表 categoryLabels:', categoryLabels);
  
  

  const legendSelected = {};
  Object.entries(props.styleConfig.nodes).forEach(([name, config]) => {
    legendSelected[name] = config.visible; // 使用英文名称作为 key
  });



  myChart.setOption({
    tooltip: {
      formatter: (params) => {
        if (params.dataType === 'node') return `<b>${params.data.name}</b> (${params.data.category})`;
        if (params.dataType === 'edge') {
          const source = props.graphData.nodes.find(n => n.id === params.data.source)?.name || '未知';
          const target = props.graphData.nodes.find(n => n.id === params.data.target)?.name || '未知';
          return `${source} -[${params.data.name}]-> ${target}`;
        }
      }
    },
    legend: {
      show: true,
      top: '20px',
      left: '20px',
      orient: 'vertical',
      data: categories.map(cat => cat.name), // 使用英文名称
      selected: legendSelected,
      formatter: function (name) {
        return categoryLabels[name] || name; // 动态映射为中文描述性文本
      },
      textStyle: { color: 'inherit' }
    },

    series: [{
      type: 'graph',
      layout: 'force',
      roam: true,
      draggable: true,
      data: nodes,
      links: links,
      categories: categories,
      label: {
        show: false,
        position: 'inside',
        fontSize: 14,
      },
      edgeSymbol: ['none', 'arrow'],
      edgeSymbolSize: [4, 10],
      edgeLabel: {
        show: true,
        position: 'middle',
        fontSize: 12,
        color: 'inherit',
        formatter: (params) => {
          const relationshipName = params.data.name;
          return relationshipName;
        }

      },
      lineStyle: { opacity: 0.8 },
      force: {
        repulsion: props.layoutConfig.repulsion,
        edgeLength: props.layoutConfig.edgeLength,
        gravity: 0.1,
        friction: 0.1,
        layoutAnimation: true,
    
      },

      itemStyle: {
        borderWidth: 1.5,
        borderColor: 'rgba(255,255,255,0.3)',
        shadowBlur: 10,
        shadowColor: 'rgba(0,0,0,0.2)'
      },
      emphasis: {
        focus: 'adjacency',
        lineStyle: {
          width: 4
        },
        edgeLabel: {
          fontSize: 14,
          backgroundColor: 'rgba(255, 255, 255, 0.7)',
          padding: [4, 8],
          borderRadius: 4
        }
      }
    }]
  }, { notMerge: true });
  
  // 更新标签可见性
  setTimeout(updateLabelVisibility, 100);
}

</script>
