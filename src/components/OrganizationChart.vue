<!-- src/components/OrganizationChart.vue -->
<template>
  <div class="organization-container" :class="{ 'dark-theme': theme === 'dark' }">
    <!-- 顶部导航栏 -->
    <div class="top-nav">
      <button class="back-btn" @click="emit('back-to-intro')" title="返回系统介绍">
        ← 返回介绍
      </button>
      <h2 class="org-title">新四军第五师组织架构沿革</h2>
      <div class="nav-spacer"></div>
    </div>
    
    <!-- 时间切片选择器 -->
    <div class="time-selector">
      <div class="time-buttons">
        <button 
          v-for="period in timePeriods" 
          :key="period.year"
          :class="['time-btn', { active: currentPeriod === period.year }]"
          @click="switchPeriod(period.year)"
        >
          <span class="time-year">{{ period.year }}</span>
          <span class="time-desc">{{ period.desc }}</span>
        </button>
      </div>
    </div>

    <!-- 组织架构图 -->
    <div ref="chartRef" class="org-chart"></div>

    <!-- 底部说明 -->
    <div class="org-footer">
      <div class="tips">
        <span class="tip-item">点击人物节点查看详细信息和关系网络</span>
        <span class="tip-item">点击单位节点查看成员构成</span>
        <span class="tip-item">切换年份查看组织架构变化</span>
      </div>
      <button class="enter-graph-btn" @click="enterFreeExplore">
        进入自由探索模式 →
      </button>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, watch, onUnmounted, computed } from 'vue';
import * as echarts from 'echarts';

const props = defineProps({
  theme: {
    type: String,
    default: 'light'
  }
});

const emit = defineEmits(['node-click', 'enter-graph', 'back-to-intro']);

const chartRef = ref(null);
let myChart = null;
const currentPeriod = ref('1941');

// 主题相关的颜色配置
const themeColors = computed(() => {
  if (props.theme === 'dark') {
    return {
      bg: '#1e2027',
      bgSecondary: '#282a36',
      text: '#e0e0e0',
      textMuted: '#999',
      primary: '#8B4513',
      primaryLight: '#CD853F',
      border: '#444',
      cardBg: 'rgba(42, 42, 42, 0.9)',
      labelBg: 'rgba(139, 69, 19, 0.2)',
      treeNode: '#DEB887',
      treeLine: '#8B4513'
    };
  } else {
    return {
      bg: '#f8f9fa',
      bgSecondary: '#ffffff',
      text: '#2C1810',
      textMuted: '#666',
      primary: '#8B4513',
      primaryLight: '#CD853F',
      border: '#8B4513',
      cardBg: 'rgba(255, 248, 220, 0.9)',
      labelBg: 'rgba(139, 69, 19, 0.05)',
      treeNode: '#DEB887',
      treeLine: '#8B4513'
    };
  }
});

// 时间段定义
const timePeriods = [
  { year: '1941', desc: '初建时期' },
  { year: '1942', desc: '军分区改编' },
  { year: '1944', desc: '豫南拓展' },
  { year: '1945', desc: '抗战末期' }
];

// 获取人物头像
function getPersonAvatar(personName) {
  try {
    const imageModules = import.meta.glob('../assets/person/images/**/*', { eager: true, as: 'url' });
    const images = Object.keys(imageModules)
      .filter(path => path.includes(`/images/${personName}/`))
      .sort()
      .map(path => imageModules[path]);
    return images.length > 0 ? images[0] : null;
  } catch (e) {
    return null;
  }
}

// 创建带头像的节点图标
async function createAvatarSymbol(avatarUrl, size = 60) {
  return new Promise((resolve) => {
    const canvas = document.createElement('canvas');
    canvas.width = size;
    canvas.height = size;
    const ctx = canvas.getContext('2d');
    
    const centerX = size / 2;
    const centerY = size / 2;
    const radius = size / 2;
    
    if (!avatarUrl) {
      // 默认样式（无头像时）
      ctx.beginPath();
      ctx.arc(centerX, centerY, radius, 0, Math.PI * 2);
      ctx.fillStyle = '#8B4513';
      ctx.fill();
      ctx.strokeStyle = '#CD853F';
      ctx.lineWidth = 3;
      ctx.stroke();
      resolve(canvas.toDataURL());
      return;
    }
    
    const img = new Image();
    img.crossOrigin = 'anonymous';
    
    img.onload = () => {
      // 绘制圆形背景
      ctx.beginPath();
      ctx.arc(centerX, centerY, radius, 0, Math.PI * 2);
      ctx.fillStyle = '#ffffff';
      ctx.fill();
      
      // 裁剪为圆形
      ctx.save();
      ctx.beginPath();
      ctx.arc(centerX, centerY, radius - 3, 0, Math.PI * 2);
      ctx.clip();
      
      // 计算图片裁剪
      const imgWidth = img.width;
      const imgHeight = img.height;
      const minSize = Math.min(imgWidth, imgHeight);
      const sourceX = (imgWidth - minSize) / 2;
      const sourceY = Math.max(0, (imgHeight - minSize) / 2 - minSize * 0.1);
      
      ctx.drawImage(
        img,
        sourceX, sourceY, minSize, minSize,
        3, 3, size - 6, size - 6
      );
      
      ctx.restore();
      
      // 绘制边框
      ctx.beginPath();
      ctx.arc(centerX, centerY, radius - 1.5, 0, Math.PI * 2);
      ctx.strokeStyle = '#8B4513';
      ctx.lineWidth = 3;
      ctx.stroke();
      
      resolve(canvas.toDataURL());
    };
    
    img.onerror = () => {
      // 加载失败时使用默认样式
      ctx.beginPath();
      ctx.arc(centerX, centerY, radius, 0, Math.PI * 2);
      ctx.fillStyle = '#8B4513';
      ctx.fill();
      resolve(canvas.toDataURL());
    };
    
    img.src = avatarUrl;
  });
}

// 组织架构数据（根据历史资料构建）
const organizationData = {
  '1941': {
    name: '新四军第五师',
    label: { fontSize: 18, fontWeight: 'bold', color: '#2C1810' },
    itemStyle: { color: '#8B4513', borderColor: '#CD853F', borderWidth: 3 },
    children: [
      {
        name: '师部领导',
        label: { fontSize: 16, color: '#2C1810' },
        itemStyle: { color: '#A0522D' },
        children: [
          { name: '李先念', title: '师长兼政委', type: 'person', isPerson: true },
          { name: '刘少卿', title: '参谋长', type: 'person', isPerson: true },
          { name: '任质斌', title: '政治部主任', type: 'person', isPerson: true }
        ]
      },
      {
        name: '下辖部队',
        label: { fontSize: 16, color: '#2C1810' },
        itemStyle: { color: '#A0522D' },
        children: [
          { name: '第十三旅', type: 'unit' },
          { name: '第十四旅', type: 'unit' },
          { name: '第十五旅', type: 'unit' },
          { name: '特务旅', type: 'unit' }
        ]
      },
      {
        name: '其他机构',
        label: { fontSize: 16, color: '#2C1810' },
        itemStyle: { color: '#A0522D' },
        children: [
          { name: '第一纵队', type: 'unit' },
          { name: '第二纵队', type: 'unit' },
          { name: '第三纵队', type: 'unit' },
          { name: '保安司令部', type: 'unit' },
          { name: '随营学校', type: 'unit' }
        ]
      }
    ]
  },
  '1942': {
    name: '新四军第五师',
    label: { fontSize: 18, fontWeight: 'bold', color: '#2C1810' },
    itemStyle: { color: '#8B4513', borderColor: '#CD853F', borderWidth: 3 },
    children: [
      {
        name: '师部领导',
        label: { fontSize: 16, color: '#2C1810' },
        itemStyle: { color: '#A0522D' },
        children: [
          { name: '李先念', title: '师长兼政委', type: 'person', isPerson: true },
          { name: '刘少卿', title: '参谋长', type: 'person', isPerson: true },
          { name: '任质斌', title: '政治部主任', type: 'person', isPerson: true }
        ]
      },
      {
        name: '军分区体系',
        label: { fontSize: 16, color: '#2C1810' },
        itemStyle: { color: '#A0522D' },
        collapsed: false,
        children: [
          { name: '第一军分区', type: 'unit' },
          { name: '第二军分区', type: 'unit' },
          { name: '第三军分区', type: 'unit' },
          { name: '第四军分区', type: 'unit' },
          { name: '第五军分区', type: 'unit' }
        ]
      },
      {
        name: '保留部队',
        label: { fontSize: 16, color: '#2C1810' },
        itemStyle: { color: '#A0522D' },
        children: [
          { name: '第十三旅', type: 'unit' }
        ]
      }
    ]
  },
  '1944': {
    name: '新四军第五师\n(兼鄂豫皖湘赣军区)',
    label: { fontSize: 18, fontWeight: 'bold', color: '#2C1810' },
    itemStyle: { color: '#8B4513', borderColor: '#CD853F', borderWidth: 3 },
    children: [
      {
        name: '师部领导',
        label: { fontSize: 16, color: '#2C1810' },
        itemStyle: { color: '#A0522D' },
        children: [
          { name: '李先念', title: '师长兼政委', type: 'person', isPerson: true },
          { name: '刘少卿', title: '参谋长', type: 'person', isPerson: true },
          { name: '任质斌', title: '政治部主任', type: 'person', isPerson: true }
        ]
      },
      {
        name: '主力部队',
        label: { fontSize: 16, color: '#2C1810' },
        itemStyle: { color: '#A0522D' },
        children: [
          { name: '第十三旅', type: 'unit' },
          { name: '豫南游击兵团', type: 'unit', tooltip: '5000余人，配合八路军南下' }
        ]
      },
      {
        name: '军分区',
        label: { fontSize: 16, color: '#2C1810' },
        itemStyle: { color: '#A0522D' },
        children: [
          { name: '第一军分区', type: 'unit' },
          { name: '第二军分区', type: 'unit' },
          { name: '第三军分区', type: 'unit' },
          { name: '第四军分区', type: 'unit' },
          { name: '第五军分区', type: 'unit' },
          { name: '第六军分区', type: 'unit' },
          { name: '第七军分区', type: 'unit' },
          { name: '第八军分区', type: 'unit' }
        ]
      }
    ]
  },
  '1945': {
    name: '新四军第五师\n(河南挺进兵团)',
    label: { fontSize: 18, fontWeight: 'bold', color: '#2C1810' },
    itemStyle: { color: '#8B4513', borderColor: '#CD853F', borderWidth: 3 },
    children: [
      {
        name: '师部领导',
        label: { fontSize: 16, color: '#2C1810' },
        itemStyle: { color: '#A0522D' },
        children: [
          { name: '李先念', title: '师长兼政委', type: 'person', isPerson: true },
          { name: '刘少卿', title: '参谋长', type: 'person', isPerson: true },
          { name: '任质斌', title: '政治部主任', type: 'person', isPerson: true }
        ]
      },
      {
        name: '野战纵队',
        label: { fontSize: 16, color: '#2C1810' },
        itemStyle: { color: '#A0522D' },
        children: [
          { name: '第十三旅', type: 'unit' },
          { name: '第十四旅', type: 'unit' },
          { name: '第十五旅', type: 'unit' }
        ]
      },
      {
        name: '地方武装',
        label: { fontSize: 16, color: '#2C1810' },
        itemStyle: { color: '#A0522D' },
        children: [
          { name: '鄂东军区', type: 'unit', tooltip: '下辖独立旅' },
          { name: '江汉军区', type: 'unit', tooltip: '下辖独立旅' }
        ]
      }
    ]
  }
};

// 初始化图表
async function initChart() {
  if (!chartRef.value) return;
  
  myChart = echarts.init(chartRef.value, null, {
    width: 'auto',
    height: 'auto'
  });
  await renderChart();
}

// 渲染图表
async function renderChart() {
  const data = JSON.parse(JSON.stringify(organizationData[currentPeriod.value]));
  
  const colors = themeColors.value;
  const isDark = props.theme === 'dark';
  
  // 动态更新所有节点的label颜色
  function updateNodeColors(node) {
    if (node.label) {
      node.label.color = colors.text;
    }
    if (node.children) {
      node.children.forEach(child => updateNodeColors(child));
    }
  }
  updateNodeColors(data);
  
  // 为人物节点添加头像
  await processNodeAvatars(data);
  
  console.log('Rendering chart with theme:', props.theme);
  console.log('Colors:', colors);
  console.log('isDark:', isDark);
  
  const option = {
    tooltip: {
      trigger: 'item',
      triggerOn: 'mousemove',
      backgroundColor: isDark ? '#2a2a2a' : '#fff',
      borderColor: colors.border,
      textStyle: {
        color: colors.text
      },
      formatter: function(params) {
        const data = params.data;
        if (data.isPerson) {
          return `
            <div style="padding: 8px;">
              <strong style="font-size: 16px; color: ${colors.text};">${data.name}</strong><br/>
              <span style="color: ${colors.textMuted};">${data.title || ''}</span><br/>
              <div style="margin-top: 8px; padding-top: 8px; border-top: 1px solid ${colors.border}; color: ${colors.primary};">
                点击查看关系网络
              </div>
            </div>
          `;
        } else if (data.type === 'unit') {
          return `
            <div style="padding: 8px;">
              <strong style="font-size: 16px; color: ${colors.text};">${data.name}</strong><br/>
              <span style="color: ${colors.textMuted};">${data.tooltip || '点击查看成员构成'}</span>
            </div>
          `;
        }
        return `<strong style="color: ${colors.text};">${data.name}</strong>`;
      }
    },
    series: [
      {
        type: 'tree',
        data: [data],
        orient: 'vertical',  // 纵向布局，从上到下
        top: '5%',
        left: '3%',
        bottom: '20%',
        right: '3%',
        layout: 'orthogonal',  // 正交布局，节点更整齐
        // edgeShape: 'polyline',  // 折线连接，更清晰
        initialTreeDepth: -1,  // 展开所有层级
        
        // 控制节点间距，防止文字重叠
        itemStyle: {
          borderWidth: 0
        },
        lineStyle: {
          width: 1.5
        },
        
        // 增加同层节点之间的水平间距
        edgeForkPosition: '50%',
        
        symbolSize: (value, params) => {
          if (params.data.isPerson) return 60;
          if (params.data.type === 'unit') return 20;
          return 30;
        },
        symbol: (value, params) => {
          if (params.data.symbolImage) {
            return 'image://' + params.data.symbolImage;
          }
          return 'circle';
        },
        label: {
          position: 'bottom',
          verticalAlign: 'top',
          align: 'center',
          fontSize: 12,  // 略微减小字体
          color: colors.text,
          distance: 20,  // 增加标签与节点的距离
          formatter: function(params) {
            if (params.data.isPerson) {
              return `{name|${params.data.name}}\n{title|${params.data.title || ''}}`;
            }
            return params.name;
          },
          rich: {
            name: {
              fontSize: 13,
              fontWeight: 'bold',
              color: colors.text,
              padding: [5, 0, 0, 0],
              lineHeight: 18
            },
            title: {
              fontSize: 10,
              color: colors.textMuted,
              padding: [2, 0, 0, 0],
              lineHeight: 14
            }
          }
        },
        leaves: {
          label: {
            position: 'bottom',
            verticalAlign: 'top',
            align: 'center',
            distance: 15
          }
        },
        emphasis: {
          focus: 'descendant',
          itemStyle: {
            borderColor: colors.primaryLight,
            borderWidth: 3,
            shadowBlur: 10,
            shadowColor: isDark ? 'rgba(205, 133, 63, 0.5)' : 'rgba(139, 69, 19, 0.5)'
          },
          label: {
            fontSize: 16,
            fontWeight: 'bold'
          }
        },
        expandAndCollapse: true,
        animationDuration: 550,
        animationDurationUpdate: 750,
        itemStyle: {
          color: colors.treeNode,
          borderColor: colors.treeLine,
          borderWidth: 2
        },
        lineStyle: {
          color: colors.treeLine,
          width: 2,
          curveness: 0.5
        }
      }
    ]
  };
  
  myChart.setOption(option);
  
  // 绑定点击事件
  myChart.off('click');
  myChart.on('click', (params) => {
    if (params.data) {
      handleNodeClick(params.data);
    }
  });
}

// 处理节点头像
async function processNodeAvatars(node) {
  if (node.isPerson) {
    const avatarUrl = getPersonAvatar(node.name);
    if (avatarUrl) {
      node.symbolImage = await createAvatarSymbol(avatarUrl, 60);
    }
  }
  
  if (node.children) {
    for (const child of node.children) {
      await processNodeAvatars(child);
    }
  }
}

// 处理节点点击
function handleNodeClick(nodeData) {
  console.log('节点点击:', nodeData);
  
  if (nodeData.isPerson) {
    // 点击人物节点，触发事件让父组件处理
    emit('node-click', {
      type: 'person',
      name: nodeData.name,
      data: nodeData
    });
  } else if (nodeData.type === 'unit') {
    // 点击单位节点
    emit('node-click', {
      type: 'unit',
      name: nodeData.name,
      data: nodeData
    });
  }
}

// 切换时间段
function switchPeriod(year) {
  currentPeriod.value = year;
}

// 进入自由探索
function enterFreeExplore() {
  emit('enter-graph');
}

// 监听时间段变化
watch(currentPeriod, () => {
  renderChart();
});

// 监听主题变化
watch(() => props.theme, (newTheme, oldTheme) => {
  console.log('Theme changed from', oldTheme, 'to', newTheme);
  console.log('ThemeColors:', themeColors.value);
  renderChart();
});

onMounted(() => {
  console.log('OrganizationChart mounted, theme:', props.theme);
  initChart();
  window.addEventListener('resize', () => {
    myChart?.resize();
  });
});

onUnmounted(() => {
  myChart?.dispose();
});
</script>

<style scoped>
.organization-container {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  background: linear-gradient(135deg, #FFF8DC 0%, #FAEBD7 100%);
  position: relative;
  transition: background 0.3s ease;
}

/* 暗色主题 */
.organization-container.dark-theme {
  background: #1e2027;
}

.top-nav {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 15px 30px;
  background: rgba(255, 255, 255, 0.95);
  border-bottom: 2px solid #8B4513;
  box-shadow: 0 2px 8px rgba(139, 69, 19, 0.1);
  transition: all 0.3s ease;
}

.dark-theme .top-nav {
  background: #282a36;
  border-bottom-color: #444;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.3);
}

.back-btn {
  padding: 8px 16px;
  background: transparent;
  border: 2px solid #8B4513;
  border-radius: 8px;
  color: #8B4513;
  font-size: 14px;
  font-weight: bold;
  cursor: pointer;
  transition: all 0.3s ease;
}

.dark-theme .back-btn {
  border-color: #CD853F;
  color: #CD853F;
}

.back-btn:hover {
  background: #8B4513;
  color: white;
  transform: translateX(-2px);
}

.dark-theme .back-btn:hover {
  background: #CD853F;
  color: #1a1a1a;
}

.org-title {
  font-size: 22px;
  font-weight: bold;
  color: #2C1810;
  margin: 0;
  text-align: center;
  text-shadow: 1px 1px 2px rgba(255, 255, 255, 0.8);
}

.dark-theme .org-title {
  color: #e0e0e0;
  text-shadow: 1px 1px 2px rgba(0, 0, 0, 0.8);
}

.nav-spacer {
  width: 100px; /* 与返回按钮宽度相同，保持标题居中 */
}

.time-selector {
  padding: 15px 30px;
  background: rgba(255, 255, 255, 0.9);
  border-bottom: 2px solid #8B4513;
  box-shadow: 0 2px 8px rgba(139, 69, 19, 0.1);
  transition: all 0.3s ease;
}

.dark-theme .time-selector {
  background: #282a36;
  border-bottom-color: #444;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.3);
}

.time-buttons {
  display: flex;
  justify-content: center;
  gap: 15px;
  flex-wrap: wrap;
}

.time-btn {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 12px 24px;
  background: linear-gradient(135deg, #f5f5f5, #ffffff);
  border: 2px solid #8B4513;
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.3s ease;
  min-width: 120px;
}

.dark-theme .time-btn {
  background: linear-gradient(135deg, #2a2a2a, #333);
  border-color: #666;
  color: #e0e0e0;
}

.time-btn:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(139, 69, 19, 0.3);
  border-color: #CD853F;
}

.dark-theme .time-btn:hover {
  box-shadow: 0 4px 12px rgba(205, 133, 63, 0.3);
  border-color: #CD853F;
}

.time-btn.active {
  background: linear-gradient(135deg, #8B4513, #CD853F);
  color: white;
  box-shadow: 0 4px 12px rgba(139, 69, 19, 0.4);
  transform: translateY(-2px);
}

.dark-theme .time-btn.active {
  background: linear-gradient(135deg, #CD853F, #DEB887);
}

.time-year {
  font-size: 18px;
  font-weight: bold;
  margin-bottom: 4px;
}

.time-btn.active .time-year,
.time-btn.active .time-desc {
  color: white;
}

.time-desc {
  font-size: 13px;
  color: #666;
}

.dark-theme .time-desc {
  color: #999;
}

.org-chart {
  flex: 1;
  width: 100%;
  min-height: 0;
  overflow: auto;  /* 允许滚动查看完整内容 */
}

.org-footer {
  padding: 15px 30px;
  background: rgba(255, 255, 255, 0.95);
  border-top: 2px solid #8B4513;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 20px;
  flex-wrap: wrap;
  transition: all 0.3s ease;
}

.dark-theme .org-footer {
  background: #282a36;
  border-top-color: #444;
}

.tips {
  display: flex;
  gap: 20px;
  flex-wrap: wrap;
  flex: 1;
}

.tip-item {
  font-size: 13px;
  color: #666;
  padding: 6px 12px;
  background: rgba(139, 69, 19, 0.05);
  border-radius: 6px;
  border-left: 3px solid #8B4513;
}

.dark-theme .tip-item {
  color: #999;
  background: rgba(205, 133, 63, 0.1);
  border-left-color: #CD853F;
}

.enter-graph-btn {
  padding: 10px 24px;
  background: linear-gradient(135deg, #8B4513, #CD853F);
  color: white;
  border: none;
  border-radius: 8px;
  font-size: 15px;
  font-weight: bold;
  cursor: pointer;
  transition: all 0.3s ease;
  box-shadow: 0 2px 8px rgba(139, 69, 19, 0.3);
}

.dark-theme .enter-graph-btn {
  background: linear-gradient(135deg, #CD853F, #DEB887);
  color: #1a1a1a;
}

.enter-graph-btn:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(139, 69, 19, 0.4);
  background: linear-gradient(135deg, #A0522D, #DEB887);
}

.dark-theme .enter-graph-btn:hover {
  background: linear-gradient(135deg, #DEB887, #F5DEB3);
}

@media (max-width: 768px) {
  .time-buttons {
    gap: 10px;
  }
  
  .time-btn {
    min-width: 100px;
    padding: 10px 16px;
  }
  
  .org-footer {
    flex-direction: column;
    align-items: stretch;
  }
  
  .tips {
    flex-direction: column;
    gap: 8px;
  }
  
  .enter-graph-btn {
    width: 100%;
  }
}
</style>
