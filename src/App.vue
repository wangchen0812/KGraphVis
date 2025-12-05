<!-- src/App.vue -->
<template>
  <div id="app-container" :class="{ 'is-mobile': isMobile }">
    
    <!-- Header 在最顶部, 占据100%宽度 -->
    <!-- 电脑端保持原样，手机端通过 CSS 调整布局 -->
    <header class="app-header">
      <MainHeader 
        v-model:currentView="currentView" 
        :theme="theme" 
        @toggle-theme="toggleTheme" 
        @run-query="runQuery"
        @set-force-label-show="value => forceLabelShow = value" 
      />
    </header>

    <!-- 主体区域 -->
    <div class="app-body">
      
      <!-- 移动端遮罩层 (仅手机端显示) -->
      <div v-if="isMobile && isMobileSidebarOpen" class="mobile-backdrop" @click="isMobileSidebarOpen = false"></div>

      <!-- 左侧边栏 (电脑端左侧固定，手机端变为抽屉) -->
      <aside class="sidebar" :class="{ 'mobile-open': isMobileSidebarOpen }">
        
        <!-- 移动端侧边栏关闭按钮 -->
        <button class="mobile-close-btn" @click="isMobileSidebarOpen = false">×</button>

        <!-- 查询面板 -->
        <QueryPanel :is-loading="isLoading" @run-query="handleRunQuery" :initial-query="initialQuery" />

        <!-- 中间可滚动区域 -->
        <div class="scrollable-area">
          <OverviewPanel 
            :is-loading="isLoading" 
            :overview="overview" 
            :raw-data="rawData"
            :editor-target-name="editor.targetName" 
            :entity-category-labels="entityCategoryLabels"
            :edge-type-labels="edgeTypeLabels" 
            :total-nodes="globalStats.totalNodes" 
            :total-edges="globalStats.totalEdges"
            @show-editor="handleShowEditor" 
          />
        </div>

        <!-- 底部固定区域 -->
        <div class="fixed-bottom">
          <!-- 条件渲染面板 -->
          <transition name="panel-fade" mode="out-in">
            <StatsPanel 
              v-if="showStats" 
              :total-nodes="globalStats.totalNodes"
              :total-person-nodes="globalStats.totalPersonNodes" 
              :total-battle-nodes="globalStats.totalBattleNodes"
              :total-event-nodes="globalStats.totalEventNodes" 
              :total-edges="globalStats.totalEdges"
              :total-comrade-edges="globalStats.totalComradeEdges"
              :total-participated-edges="globalStats.totalParticipatedEdges"
              :total-family-edges="globalStats.totalFamilyEdges"
              @run-query="handleRunQuery"
            />
            <LayoutPanel v-else v-model:layout-config="layoutConfig" />
          </transition>

          <!-- 切换按钮 -->
          <div class="toggle-button-container">
            <button class="toggle-button" @click="togglePanel" :title="showStats ? '切换到布局设置' : '切换到统计信息'">
              <span>{{ showStats ? '切换到布局设置' : '切换到统计信息' }}</span>
            </button>
          </div>
        </div>
      </aside>

      <!-- 主内容区 -->
      <main class="main-content">
        
        <!-- 移动端：悬浮的“筛选”按钮 (用于打开侧边栏) -->
        <button class="mobile-fab-btn" @click="isMobileSidebarOpen = true" v-if="isMobile && !showIntroduction">
          <span>🔍</span>
        </button>

        <SystemIntroduction 
          v-if="showIntroduction"
          @enter-organization="handleEnterOrganization"
          @enter-system="handleEnterSystem"
          class="view-full-height"
        />

        <!-- 组织架构图视图 -->
        <div v-if="!showIntroduction && currentView === 'organization'" class="organization-wrapper view-full-height">
          <OrganizationChart 
            :theme="theme"
            @node-click="handleOrganizationNodeClick"
            @enter-graph="handleEnterFreeExplore"
            @back-to-intro="handleBackToIntro"
          />
        </div>

        <!-- 图谱视图 -->
        <div v-if="!showIntroduction && !isLoading && currentView === 'graph'" class="graph-wrapper view-full-height">
          <GraphChart 
            :graph-data="filteredData" 
            :style-config="styleConfig" 
            :layout-config="layoutConfig"
            :force-label-show="forceLabelShow" 
            :key="chartKey" 
            :entityCategoryLabels="entityCategoryLabels"
            :edgeTypeLabels="edgeTypeLabels" 
            @legend-select-changed="handleLegendChange"
            @query-related-nodes="handleRelatedNodesQuery" 
            @node-select="handleNodeSelect" 
            @edge-select="handleEdgeSelect"
            @clear-select="handleClearSelect" 
          />

          <TimeSlider 
            v-if="TimeSliderCurrentView" 
            :min-date="minGraphDate" 
            :max-date="maxGraphDate"
            :time-period-labels="timePeriodMap" 
            v-model:selected-range="currentSelectedRange" 
          />
        </div>
        
        <!-- 表格视图 -->
        <div v-if="!showIntroduction && !isLoading && currentView === 'table'" class="table-view view-full-height">
          <TableView :table-data="tableData" />
        </div>

        <!-- AI视图 -->
        <div v-if="!showIntroduction && !isLoading && currentView === 'ai'" class="ai-view view-full-height">
          <AIChat @graph-query-result="handleAIGraphQuery" />
        </div>

        <!-- 加载状态 -->
        <div v-if="!showIntroduction && isLoading" class="loading-overlay">
          <p>加载中...</p>
        </div>

        <!-- 右边属性区 (电脑端右上角浮动，手机端底部弹窗) -->
        <!-- 增加 active 类控制手机端动画 -->
        <div class="info-panel" 
             :class="{ 'info-panel-active': selectedItem }"
             v-if="!showIntroduction && (currentView === 'graph' || currentView === 'table')">
             
          <!-- 手机端收起按钮 -->
          <button class="mobile-info-close" @click="handleClearSelect" v-if="isMobile && selectedItem">▼ 收起详情</button>
          
          <InfoPanel 
            v-if="selectedItem"
            :selected-item="selectedItem" 
            :nodes="rawData.nodes" 
            :entity-category-labels="entityCategoryLabels"
            :edge-type-labels="edgeTypeLabels" 
            :property-labels="propertyLabels" 
          />
        </div>
      </main>

    </div>

    <!-- 样式编辑器 -->
    <StyleEditor 
      :visible="editor.visible" 
      :position="editor.position" 
      :target-type="editor.targetType"
      :target-name="editor.targetName" 
      :config="activeEditorConfig" 
      :available-props="availableLabelProps"
      :entityCategoryLabels="entityCategoryLabels" 
      :edgeTypeLabels="edgeTypeLabels" 
      @close="editor.visible = false"
      @update-style="handleStyleUpdate" 
      @update-position="handleEditorMove" 
    />
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, watch } from 'vue';
import { useDark, useToggle, useWindowSize } from '@vueuse/core';

// 导入子组件
import GraphChart from './components/GraphChart.vue';
import TableView from './components/TableView.vue';
import StyleEditor from './components/StyleEditor.vue';
import QueryPanel from './components/QueryPanel.vue';
import MainHeader from './components/MainHeader.vue';
import OverviewPanel from './components/OverviewPanel.vue';
import InfoPanel from './components/InfoPanel.vue';
import LayoutPanel from './components/LayoutPanel.vue';
import TimeSlider from './components/TimeSlider.vue';
import AIChat from './components/AIChat.vue';
import SystemIntroduction from './components/SystemIntroduction.vue'
import StatsPanel from './components/StatsPanel.vue';
import OrganizationChart from './components/OrganizationChart.vue';

// 导入工具函数
import { formatProperty } from './utils/formatters.js';

// ------------------- 移动端适配逻辑 -------------------
const { width } = useWindowSize();
const isMobile = computed(() => width.value < 768);
const isMobileSidebarOpen = ref(false);

// 包装 runQuery，在移动端查询时自动收起侧边栏
async function handleRunQuery(cypher) {
  if (isMobile.value) {
    isMobileSidebarOpen.value = false;
  }
  await runQuery(cypher);
}
// ----------------------------------------------------

// 模式层定义
const entityCategoryLabels = {
  Person: '人物',
  前辈: '前辈',
  后代: '后代',
  后代二代: '后代二代',
  后代三代: '后代三代',
  Event: '事件',
  教育和工作经历: '教育和工作经历',
  参加的战役战斗: '参加的战役战斗',
  战役战斗: '战役战斗',
  一代: '一代',
  后代: '后代',
  生平事件: '教育和工作经历',
  革命事件: '教育和工作经历',
  战役事件: '参加的战役战斗',
};

// 控制左侧边栏的文本展示
const edgeTypeLabels = {
  PARTICIPATED_IN: '参与关系',
  COMRADE_WITH: '战友关系',
  COMRADE: '战友关系',
  FAMILY_WITH: '亲友关系',
  INVOLVED_IN_BATTLE: '参与关系',
  POSSIBLE_SAME_AS: '可能是同一人',
  INFERRED_PARTICIPATED_IN: '推断参与关系',
  INFERRED_COMRADE_WITH: '推断战友关系',
};

const propertyLabels = {
  aliases: '曾用名', gender: '性别', category: '类别', generation: '代际',
  new_fourth_army_fifth_division: '五师前辈', join_party_date: '入党时间',
  join_revolution_date: '参加革命时间', person_category: '人物类别',
  birth_date: '出生日期', death_date: '逝世日期', birth_place: '籍贯',
  probability: '概率', relationship: '关系', relationship_type: '关系类型',
  relationship_verb: '同事关系', time_period: '时期', time_value: '时间',
  time_start: '开始时间', time_end: '结束时间', location: '地点',
  organization: '组织', institution: '机构', position: '职位',
  event_name: '事件名称', relationship_description: '关系描述',
  relationship_to_event: '与事件的关系', is_family_member: '是否亲属',
  background: '背景', belligerents: '交战方', key_figures: '主要领导',
  impact: '影响', time_details: '时间', location_details: '地点',
  process_and_tactics: '战术', result: '结果', updated_at: '合并更新时间',
  new_fourth_army_battle: '五师战役', contribution: '贡献', role: '角色',
  battle_time:'作战时间', battle_area:'作战地区', our_forces:'我军参战部队',
  enemy_forces:'敌军参战部队', battle_process:'作战经过', battle_result:'作战结果',
  inference_confidence: '推理置信度', inference_metadata: '推理元数据',
  inference_reasoning: '推理过程', inference_source: '推理来源',
  battle_event_id: '战役事件ID', battle_event_name: '战役事件名称',
  source_type: '溯源类型', source_info: '溯源信息', source_text: '溯源文本',
  created_at: '创建时间',
};

// 定义时期-时间段映射表
const timePeriodMap = {
  '早期革命时期': { start: '1921-07-01', end: '1927-10-01' },
  '土地革命战争时期': { start: '1927-10-02', end: '1937-07-06' },
  '抗日战争时期': { start: '1937-07-07', end: '1945-09-02' },
  '解放战争时期': { start: '1945-09-03', end: '1949-09-30' },
  '新中国成立初期': { start: '1949-10-01', end: '1956-12-31' },
  '社会主义建设探索时期': { start: '1957-01-01', end: '1966-05-15' },
  '文化大革命时期': { start: '1966-05-16', end: '1976-10-06' },
  '改革开放初期': { start: '1976-10-07', end: '1992-01-01' },
  '改革开放深化时期': { start: '1992-01-02', end: '2012-11-14' },
  '新时代': { start: '2012-11-15', end: '2025-01-01' },
  '中华人民共和国成立后': { start: '1949-10-01', end: '2025-12-31' }
};

// --- STATE MANAGEMENT --- 
const rawData = reactive({ nodes: [], links: [] });
const tableData = reactive({ headers: [], rows: [] });
const currentView = ref('organization'); 
const TimeSliderCurrentView = ref(false);
const showIntroduction = ref(true); 
const showStats = ref(true); 
const togglePanel = () => { showStats.value = !showStats.value; };
const chartKey = ref(0);
const editor = reactive({ visible: false, position: { top: 0, left: 0 }, targetType: null, targetName: null });
const styleConfig = reactive({ nodes: {}, edges: {} });
const layoutConfig = reactive({ repulsion: 400, edgeLength: 200 });
const forceLabelShow = ref('on');
const isLoading = ref(false); 
const selectedItem = ref(null);
const globalStats = reactive({ totalNodes: 0, totalPersonNodes: 0, totalBattleNodes: 0, totalEventNodes: 0, totalEdges: 0, totalComradeEdges: 0, totalParticipatedEdges: 0, totalFamilyEdges: 0 });
const initialQuery = 'MATCH (n:Person) RETURN n';
const minGraphDate = ref(new Date('1900-01-01'));
const maxGraphDate = ref(new Date('2025-12-31'));
const minCurrentSelected = ref(new Date('1941-01-01'));
const maxCurrentSelected = ref(new Date('1945-10-01'));
const currentSelectedRange = ref([minCurrentSelected.value, maxCurrentSelected.value]); 

// --- API & DATA HANDLING ---
async function runQuery(cypher) {
  isLoading.value = true;
  editor.visible = false;
  handleClearSelect();
  try {
    console.log("查询Cypher语句:", cypher);
    const apiUrl = import.meta.env.VITE_API_URL;
    const response = await fetch(`${apiUrl}/graph`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ cypher: cypher }),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}: ${response.statusText}`);
    const result = await response.json();
    if (result.error) throw new Error(result.error);

    if (result.type === 'graph') {
      const nodes = result.data.nodes || [];
      nodes.forEach(n => {
        if ((n.category === 'Event' || n.category === 'Battle') && n.properties?.category) {
          n.category = n.properties.category;
        }
        if ((n.category === 'Person') && n.properties?.generation) {
          n.category = n.properties.generation;
        }
      });
      rawData.nodes = nodes;
      rawData.links = result.data.links || [];
      tableData.headers = [];
      tableData.rows = [];
      initializeStyleConfig();
      currentView.value = 'graph';
      updateGraphDateRange();
    } else {
      tableData.headers = result.data.headers || [];
      tableData.rows = result.data.rows || [];
      rawData.nodes = []; rawData.links = [];
      currentView.value = 'table';
    }
  } catch (e) {
    console.error("查询或处理数据时出错:", e);
  } finally {
    isLoading.value = false;
    chartKey.value++;
  }
}

function initializeStyleConfig() {
  const nodeCategories = [...new Set(rawData.nodes.map(n => n.category))];
  const edgeTypes = [...new Set(rawData.links.map(l => l.name))];
  const categoryColors = {
    'Person': '#F47F72', '前辈': '#F47F72', '后代': '#BDBADB', '子辈': '#E4BEBE', '孙辈': '#8DD1C6', 
    'Event': '#F2C94C', '教育和工作经历': '#FBB463', '参加的战役战斗': '#80B1D3', '战役战斗': '#C0B1D3', 
    'Grandparent': '#F47F72', 'Organization': '#FBF8B4', 'Battle': '#80B1D3', 'EducationalInstitution': '#BDBADB', 
    'Child': '#8DD1C6', 'Parent': '#FBB463'
  };
  const defaultColors = ['#8be9fd', '#50fa7b', '#ff79c6', '#bd93f9', '#ff6e6e', '#f1fa8c'];
  const newNodesConfig = {};
  nodeCategories.forEach((cat, i) => {
    const color = categoryColors[cat] || defaultColors[i % defaultColors.length];
    newNodesConfig[cat] = {
      visible: true, color: color, size: 50, labelProp: 'name',
      labelFormatter: (n) => {
        const isPersonLike = cat === 'Person' || cat === '子辈' || cat === '孙辈';
        if (!isPersonLike) return n.name;
        const gen = n.properties?.generation || n.generation || cat;
        if (gen === '子辈' || gen === '孙辈') return n.name || '';
        return n.name || '';
      }
    };
  });
  styleConfig.nodes = newNodesConfig;
  const newEdgesConfig = {};
  edgeTypes.forEach((type) => {
    newEdgesConfig[type] = {
      visible: true, color: '#6272a4', width: 1.5, labelProp: 'dynamic',
      labelFormatter: (l) => l.properties.relationship || l.properties.relationship_type || l.properties.relationship_to_event || l.properties.relationship_verb || l.properties.role || l.properties.type
    };
  });
  styleConfig.edges = newEdgesConfig;
}

async function fetchGlobalStats() {
  try {
    const apiUrl = import.meta.env.VITE_API_URL;
    const fetchC = (cypher) => fetch(`${apiUrl}/graph`, { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({cypher})});
    const res = await Promise.all([
      fetchC('MATCH (n) RETURN count(n) AS total'),
      fetchC('MATCH (n:Person) RETURN count(n) AS total'),
      fetchC('MATCH (n:Event) WHERE n.category IN ["参加的战役战斗", "战役战斗"] RETURN count(n) AS total'),
      fetchC('MATCH (n:Event {category:"教育和工作经历"}) RETURN count(n) AS total'),
      fetchC('MATCH ()-[r]->() RETURN count(r) AS total'),
      fetchC('MATCH ()-[r:COMRADE_WITH|COMRADE|INFERRED_COMRADE_WITH]->() RETURN count(r) AS total'),
      fetchC('MATCH ()-[r:PARTICIPATED_IN|INVOLVED_IN_BATTLE|INFERRED_PARTICIPATED_IN]->() RETURN count(r) AS total'),
      fetchC('MATCH ()-[r:FAMILY_WITH]->() RETURN count(r) AS total')
    ]);
    const data = await Promise.all(res.map(r => r.json()));
    globalStats.totalNodes = data[0].data?.rows[0]?.total || 0;
    globalStats.totalPersonNodes = data[1].data?.rows[0]?.total || 0;
    globalStats.totalBattleNodes = data[2].data?.rows[0]?.total || 0;
    globalStats.totalEventNodes = data[3].data?.rows[0]?.total || 0;
    globalStats.totalEdges = data[4].data?.rows[0]?.total || 0;
    globalStats.totalComradeEdges = data[5].data?.rows[0]?.total || 0;
    globalStats.totalParticipatedEdges = data[6].data?.rows[0]?.total || 0;
    globalStats.totalFamilyEdges = data[7].data?.rows[0]?.total || 0;
  } catch (e) {
    console.error("获取全局统计数据失败:", e);
  }
}

function normalizeLinkTime(link) {
  const properties = link.properties || {};
  let dateString = properties.time_start || properties.time_end || properties.time_value;
  let startDate = null, endDate = null;
  if (dateString) {
    const matchYearMonth = String(dateString).match(/(\d{4})年(\d{1,2})月/);
    const matchYear = String(dateString).match(/(\d{4})年/);
    if (matchYearMonth) {
      const y = parseInt(matchYearMonth[1]), m = parseInt(matchYearMonth[2]);
      startDate = new Date(y, m - 1, 1); endDate = new Date(y, m, 0);
    } else if (matchYear) {
      const y = parseInt(matchYear[1]);
      startDate = new Date(y, 0, 1); endDate = new Date(y, 11, 31);
    }
    if (properties.time_start && properties.time_end) {
        const startMatch = String(properties.time_start).match(/(\d{4})年(\d{1,2})月?/);
        const endMatch = String(properties.time_end).match(/(\d{4})年(\d{1,2})月?/);
        if (startMatch) { startDate = new Date(parseInt(startMatch[1]), (startMatch[2] ? parseInt(startMatch[2]) : 1) - 1, 1); }
        if (endMatch) { 
            const y = parseInt(endMatch[1]), m = endMatch[2] ? parseInt(endMatch[2]) : 12;
            endDate = endMatch[2] ? new Date(y, m, 0) : new Date(y, 11, 31);
        }
    }
  } 
  if (!startDate && !endDate) {
      if (properties.time_start && properties.time_end) {
        startDate = new Date(properties.time_start); endDate = new Date(properties.time_end);
      } else if (properties.time_value) {
        const timeVal = String(properties.time_value);
        if (timeVal.match(/^\d{4}-\d{2}$/)) {
          startDate = new Date(timeVal + '-01'); endDate = new Date(startDate.getFullYear(), startDate.getMonth() + 1, 0);
        } else {
          startDate = new Date(timeVal); endDate = new Date(timeVal);
        }
      } else if (properties.time_period && timePeriodMap[properties.time_period]) {
        const p = timePeriodMap[properties.time_period];
        startDate = new Date(p.start); endDate = new Date(p.end);
      }
  }
  startDate = isNaN(startDate?.getTime()) ? null : startDate;
  endDate = isNaN(endDate?.getTime()) ? null : endDate;
  if (startDate && !endDate) { endDate = new Date(startDate); endDate.setDate(startDate.getDate() + 1); }
  if (endDate && !startDate) { startDate = new Date(endDate); startDate.setDate(endDate.getDate() - 1); }
  return [startDate, endDate];
}

function updateGraphDateRange() {
  let tempMin = null, tempMax = null;
  rawData.links.forEach(link => {
    const [s, e] = normalizeLinkTime(link);
    if (s && (!tempMin || s < tempMin)) tempMin = s;
    if (e && (!tempMax || e > tempMax)) tempMax = e;
  });
  if (tempMin && tempMax) { minGraphDate.value = tempMin; maxGraphDate.value = tempMax; }
  else { minGraphDate.value = new Date('1941-01-01'); maxGraphDate.value = new Date('1945-10-01'); }
  currentSelectedRange.value = [minGraphDate.value, maxGraphDate.value];
}

function handleShowEditor({ type, name, event }) {
  const rect = event.currentTarget.getBoundingClientRect();
  editor.targetType = type; editor.targetName = name;
  editor.position = { top: rect.top, left: rect.right + 10 };
  editor.visible = true;
}

function handleStyleUpdate({ key, value }) {
  if (!editor.targetName) return;
  const config = styleConfig[editor.targetType]?.[editor.targetName];
  if (config) {
    config[key] = value;
    if (key === 'labelProp') {
      if (editor.targetType === 'nodes') config.labelFormatter = (n) => n.properties[value] || n[value] || '';
      else config.labelFormatter = (l) => (value === 'none') ? '' : l.properties[value] || '';
    }
  }
}

function handleEditorMove(p) { editor.position.top = p.top; editor.position.left = p.left; }
function handleLegendChange(s) { Object.keys(s).forEach(c => { if (styleConfig.nodes[c]) styleConfig.nodes[c].visible = s[c]; }); }
async function handleRelatedNodesQuery(name) { isLoading.value = true; try { await runQuery(`MATCH p= (n)-[*1]-(x) WHERE n.name='${name}' RETURN p`); } finally { isLoading.value = false; } }

function handleNodeSelect(nodeData) {
  if (!nodeData || !nodeData.id) return;
  const fullNode = rawData.nodes.find(n => n.id === nodeData.id);
  if (!fullNode) return;
  if (selectedItem.value?.data?.id === fullNode.id) selectedItem.value = null;
  else {
    const cloned = { ...fullNode, properties: { ...(fullNode.properties || {}) } };
    const gen = cloned.properties?.generation || fullNode.category;
    if (gen === '子辈' || gen === '孙辈') { delete cloned.properties.gender; delete cloned.properties.aliases; }
    selectedItem.value = { dataType: 'node', data: cloned };
  }
}

function handleEdgeSelect(edgeData) {
  if (!edgeData || !edgeData.source || !edgeData.target) return;
  const fullLink = rawData.links.find(l => l.source === edgeData.source && l.target === edgeData.target && l.name === edgeData.name && l.properties.event_name === edgeData.properties.event_name);
  if (!fullLink) return;
  selectedItem.value = { dataType: 'edge', data: { ...fullLink, properties: fullLink.properties || {} } };
}

function handleClearSelect() { selectedItem.value = null; }
function handleEnterOrganization() { showIntroduction.value = false; currentView.value = 'organization'; }
function handleEnterSystem() { showIntroduction.value = false; currentView.value = 'graph'; runQuery(initialQuery); }

async function handleOrganizationNodeClick(nodeData) {
  if (nodeData.type === 'person') {
    await runQuery(`MATCH p=(n:Person {name:'${nodeData.name}'})-[*1]-(x) RETURN p LIMIT 100`);
    currentView.value = 'graph';
  } else if (nodeData.type === 'unit') {
    const isLate = ['鄂东军区', '江汉军区'].includes(nodeData.name);
    const filter = isLate ? "(r.time_period IS NULL OR r.time_period IN ['抗日战争时期', '解放战争时期'])" : "(r.time_period IS NULL OR r.time_period = '抗日战争时期')";
    const q = `MATCH (p:Person)-[r:PARTICIPATED_IN|INFERRED_PARTICIPATED_IN]->(e:Event) WHERE (e.name =~ '(?i).*新四军第五师.*${nodeData.name}.*' OR e.name =~ '(?i).*${nodeData.name}.*新四军第五师.*' OR e.name =~ '(?i).*中原军区.*${nodeData.name}.*' OR e.organization =~ '(?i).*新四军第五师.*${nodeData.name}.*' OR e.organization =~ '(?i).*${nodeData.name}.*新四军第五师.*' OR e.organization =~ '(?i).*中原军区.*${nodeData.name}.*' OR r.institution =~ '(?i).*新四军第五师.*${nodeData.name}.*' OR r.institution =~ '(?i).*${nodeData.name}.*新四军第五师.*' OR r.institution =~ '(?i).*中原军区.*${nodeData.name}.*' OR (e.name =~ '(?i).*豫鄂.*${nodeData.name}.*' OR r.institution =~ '(?i).*豫鄂.*${nodeData.name}.*') OR (e.name = '${nodeData.name}' OR e.organization = '${nodeData.name}' OR r.institution = '${nodeData.name}')) AND ${filter} RETURN p, r, e UNION ALL MATCH (p1:Person)-[r:COMRADE_WITH|INFERRED_COMRADE_WITH]->(p2:Person) WHERE r.event_name =~ '(?i).*新四军第五师.*${nodeData.name}.*' OR r.event_name =~ '(?i).*${nodeData.name}.*新四军第五师.*' OR r.event_name =~ '(?i).*中原军区.*${nodeData.name}.*' OR r.event_name =~ '(?i).*豫鄂.*${nodeData.name}.*' OR r.event_name = '${nodeData.name}' RETURN p1 as p, r, p2 as e UNION ALL MATCH (p:Person)-[r:PARTICIPATED_IN|INFERRED_PARTICIPATED_IN]->(e:Event) WHERE r.battle_event_name =~ '(?i).*新四军第五师.*${nodeData.name}.*' OR r.battle_event_name =~ '(?i).*${nodeData.name}.*新四军第五师.*' OR r.battle_event_name =~ '(?i).*中原军区.*${nodeData.name}.*' OR r.battle_event_name =~ '(?i).*豫鄂.*${nodeData.name}.*' OR r.battle_event_name = '${nodeData.name}' AND ${filter} RETURN p, r, e LIMIT 200`;
    await runQuery(q);
    currentView.value = 'graph';
  }
}

function handleEnterFreeExplore() { currentView.value = 'graph'; runQuery(initialQuery); }
function handleBackToIntro() { showIntroduction.value = true; currentView.value = 'organization'; }
function handleAIGraphQuery(res) { 
  if (res.type === 'graph' && res.data) {
    const nodes = res.data.nodes || [];
    nodes.forEach(n => { if (n.category === 'Event' && n.properties?.category) n.category = n.properties.category; });
    rawData.nodes = nodes; rawData.links = res.data.links || [];
    tableData.headers = []; tableData.rows = [];
    initializeStyleConfig(); currentView.value = 'graph'; updateGraphDateRange(); chartKey.value++;
  }
}

const theme = computed(() => isDark.value ? 'dark' : 'light');
const overview = computed(() => {
  const nodes = new Map(), edges = new Map();
  if (rawData.nodes) rawData.nodes.forEach(n => { if (!nodes.has(n.category)) nodes.set(n.category, []); nodes.get(n.category).push(n); });
  if (rawData.links) rawData.links.forEach(l => { if (!edges.has(l.name)) edges.set(l.name, []); edges.get(l.name).push(l); });
  return { nodes, edges };
});
const activeEditorConfig = computed(() => (!editor.targetName || !styleConfig[editor.targetType]?.[editor.targetName]) ? {} : styleConfig[editor.targetType][editor.targetName]);
const availableLabelProps = computed(() => {
  if (!editor.targetName) return [];
  const { targetType, targetName } = editor;
  if (targetType === 'nodes') {
    const s = rawData.nodes?.find(n => n.category === targetName);
    return !s ? ['name', 'id', 'category'] : [...new Set(['name', 'id', 'category', ...Object.keys(s.properties || {})])];
  } else {
    const s = rawData.links?.find(l => l.name === targetName);
    return !s ? ['type'] : [...new Set(['type', ...Object.keys(s.properties || {})])];
  }
});
const filteredData = computed(() => {
  if (!rawData.nodes?.length || !styleConfig.nodes || !Object.keys(styleConfig.nodes).length) return { nodes: [], links: [] };
  const hasTime = rawData.links.some(l => l.properties?.time_start || l.properties?.time_end || l.properties?.time_value || l.properties?.time_period);
  const visibleCats = Object.keys(styleConfig.nodes).filter(c => styleConfig.nodes[c]?.visible);
  let fNodes = [], fLinks = [];
  if (hasTime) {
    TimeSliderCurrentView.value = true;
    const [start, end] = currentSelectedRange.value;
    const timeLinks = rawData.links.filter(l => {
       const props = l.properties || {};
       return props.time_start || props.time_end || props.time_value || props.time_period;
    });
    const nonTimeLinks = rawData.links.filter(l => !timeLinks.includes(l));
    const validTimeLinks = timeLinks.filter(l => { const [s, e] = normalizeLinkTime(l); return s <= end && e >= start; });
    const allLinks = [...validTimeLinks, ...nonTimeLinks];
    const validNodeIds = new Set(); allLinks.forEach(l => { validNodeIds.add(l.source); validNodeIds.add(l.target); });
    const linkedNodeIds = new Set(); rawData.links.forEach(l => { linkedNodeIds.add(l.source); linkedNodeIds.add(l.target); });
    fNodes = rawData.nodes.filter(n => visibleCats.includes(n.category) && (validNodeIds.has(n.id) || !linkedNodeIds.has(n.id)));
    const fNodeIds = new Set(fNodes.map(n => n.id));
    fLinks = allLinks.filter(l => fNodeIds.has(l.source) && fNodeIds.has(l.target) && styleConfig.edges[l.name]?.visible !== false);
  } else {
    TimeSliderCurrentView.value = false;
    fNodes = rawData.nodes.filter(n => visibleCats.includes(n.category));
    const fNodeIds = new Set(fNodes.map(n => n.id));
    fLinks = rawData.links.filter(l => fNodeIds.has(l.source) && fNodeIds.has(l.target) && styleConfig.edges[l.name]?.visible !== false);
  }
  return { nodes: fNodes, links: fLinks };
});
const isDark = useDark(); const toggleDark = useToggle(isDark);
function toggleTheme() { toggleDark(); document.body.className = theme.value + '-theme'; chartKey.value++; }
watch(currentView, (n) => { if (n === 'graph' && !showIntroduction.value && !rawData.nodes.length) runQuery(initialQuery); });
onMounted(() => { document.body.className = theme.value + '-theme'; fetchGlobalStats(); });
</script>

<style scoped>
/* ==========================================================================
   SECTION 1: 电脑端样式 (完全保留原样)
   注意：这里不包含任何移动端的 hack，确保在 PC 上看起来和原版一模一样。
   ========================================================================== */

#app-container {
  display: flex;
  flex-direction: column;
  height: 100vh;
  background-color: var(--bg-primary);
  color: var(--text-primary);
}

.app-header {
  width: 100%;
  flex-shrink: 0;
  background-color: var(--bg-secondary);
  border-bottom: 1px solid var(--border-color);
  z-index: 100;
}

.app-body {
  display: flex;
  flex: 1;
  overflow: hidden;
  flex-direction: row;
}

.main-content {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.sidebar {
  width: 288px;
  flex-shrink: 0;
  background-color: var(--bg-secondary);
  border-right: 2px solid var(--border-color);
  display: flex;
  flex-direction: column;
  height: 100%;
  position: relative;
}

.scrollable-area {
  flex: 1;
  overflow-y: auto;
  min-height: 0;
}

.fixed-bottom {
  border-top: 1px solid var(--border-color);
  background-color: var(--bg-secondary);
}

.toggle-button-container {
  padding: 4px;
}

.toggle-button {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  padding: 4px 6px;
  background-color: var(--bg-primary);
  border: 1px solid var(--border-color);
  border-radius: 2px;
  cursor: pointer;
  transition: all 0.2s;
}

.toggle-button:hover {
  background-color: var(--bg-hover);
}

.panel-fade-enter-active,
.panel-fade-leave-active {
  transition: opacity 0.2s;
}

.panel-fade-enter-from,
.panel-fade-leave-to {
  opacity: 0;
}

.graph-wrapper,
.organization-wrapper,
.table-view,
.ai-view {
  flex: 1;
  position: relative;
  overflow: hidden;
}

.organization-wrapper {
  background: linear-gradient(135deg, #FFF8DC 0%, #FAEBD7 100%);
}

.table-view {
  padding: 24px;
}

/* 解决 AI 窗口靠上的问题：确保它撑满父容器 */
.ai-view {
  padding: 16px;
  display: flex;
  flex-direction: column;
  height: 100%; /* 强制撑满 */
}

.loading-overlay {
  width: 100%;
  height: 100%;
  display: flex;
  justify-content: center;
  align-items: center;
  font-size: 1.5rem;
  color: var(--text-muted);
}

/* 电脑端 InfoPanel 依然是固定/绝对定位 */
.info-panel {
  position: fixed;
  top: 80px; 
  right: 10px; 
  width: 350px;
  z-index: 300; /* 确保在顶层 */
}

/* 隐藏移动端专属元素 (在电脑端不可见) */
.mobile-fab-btn, 
.mobile-close-btn, 
.mobile-backdrop, 
.mobile-info-close {
  display: none;
}

/* ==========================================================================
   SECTION 2: 移动端适配 (仅当屏幕宽度 < 768px 时生效)
   这里使用覆盖样式，不修改上面的基础样式
   ========================================================================== */
@media (max-width: 768px) {
  
  /* 1. 整体布局调整 */
  .app-body {
    position: relative; /* 允许子元素绝对定位 */
  }

  /* 2. 侧边栏改为抽屉 */
  .sidebar {
    position: fixed;
    top: 0; 
    left: 0; 
    bottom: 0;
    width: 85%; /* 占宽85% */
    max-width: 320px;
    transform: translateX(-100%); /* 默认隐藏 */
    transition: transform 0.3s ease;
    z-index: 1000; /* 覆盖一切 */
    box-shadow: 2px 0 12px rgba(0,0,0,0.3);
  }
  
  .sidebar.mobile-open {
    transform: translateX(0);
  }

  /* 3. 遮罩层 */
  .mobile-backdrop {
    display: block;
    position: fixed;
    inset: 0;
    background: rgba(0,0,0,0.5);
    z-index: 999;
  }

  /* 4. 关闭按钮与悬浮按钮 */
  .mobile-close-btn {
    display: block;
    position: absolute;
    top: 10px; right: 10px;
    background: transparent; border: none;
    font-size: 24px; padding: 5px;
    z-index: 10;
  }

  .mobile-fab-btn {
    display: flex;
    align-items: center;
    justify-content: center;
    position: absolute;
    top: 10px; left: 10px;
    width: 40px; height: 40px;
    border-radius: 50%;
    background: #d32f2f;
    color: white;
    box-shadow: 0 2px 8px rgba(0,0,0,0.3);
    z-index: 400;
    border: none;
    font-size: 16px;
  }

  /* 5. InfoPanel 改为底部弹窗 (Bottom Sheet) */
  .info-panel {
    position: fixed;
    top: auto;      /* 覆盖 top: 80px */
    right: 0;       /* 覆盖 right: 10px */
    bottom: 0;
    left: 0;
    width: 100%;    /* 覆盖 width: 350px */
    height: 60vh;   /* 占屏 60% */
    max-height: 60vh;
    border-radius: 16px 16px 0 0;
    background-color: var(--bg-secondary);
    transform: translateY(100%);
    transition: transform 0.3s ease-out;
    box-shadow: 0 -4px 16px rgba(0,0,0,0.2);
    display: flex;
    flex-direction: column;
  }

  .info-panel.info-panel-active {
    transform: translateY(0);
  }

  .mobile-info-close {
    display: block;
    width: 100%;
    padding: 12px;
    text-align: center;
    background: var(--bg-hover);
    border: none;
    border-bottom: 1px solid var(--border-color);
    color: var(--text-muted);
    font-size: 14px;
    border-radius: 16px 16px 0 0;
  }

  /* 6. 解决 AI 窗口、表格在手机上的滚动问题 */
  .view-full-height {
    height: 100%;
    overflow-y: auto; /* 允许内部滚动 */
    padding-bottom: 20px;
  }

  /* 组织架构图在手机端通常需要横向滚动 */
  .organization-wrapper {
    overflow: auto; 
  }
}
</style>
