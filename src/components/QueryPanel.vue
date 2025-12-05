<!-- src/components/QueryPanel.vue -->
<template>
  <div class="query-panel-container">
    <el-tabs v-model="activeName" type="border-card" class="demo-tabs">


      <!-- 1. 人物查询（合并人物关系和生平事件） -->
      <el-tab-pane name="person">
        <template #label>
          <span class="custom-tabs-label">
            <span>人物</span>
          </span>
        </template>
        <div>
          <el-form :model="personForm" label-width="auto" style="max-width: 300px">
            <!-- 人物姓名 -->
            <el-form-item label="姓名:">
              <el-input v-model="personForm.name" placeholder="请输入人物姓名" />
            </el-form-item>

            <!-- 查询类别 -->
            <el-form-item label="查询类别:">
              <el-select v-model="personForm.queryType" placeholder="请选择查询类别" style="width: 100%;">
                <el-option label="人物关系" value="relationship" />
                <el-option label="生平事件" value="event" />
              </el-select>
            </el-form-item>

            <!-- 人物关系的选项 -->
            <el-form-item label="关系类型:" v-if="personForm.queryType === 'relationship'">
              <el-select v-model="personForm.hops" placeholder="请选择">
                <el-option label="直接关系" value="1" />
                <el-option label="推断战友关系" value="2" />
              </el-select>
            </el-form-item>

            <!-- 生平事件的选项 -->
            <el-form-item label="事件类型:" v-if="personForm.queryType === 'event'">
              <el-select v-model="personForm.eventTypes" multiple placeholder="可多选" style="width: 100%;">
                <el-option v-for="item in eventTypeOptions" :key="item.value" :label="item.label" :value="item.value" />
              </el-select>
            </el-form-item>

            <!-- 查询按钮 -->
            <el-form-item>
              <el-button style="width: 100%;" color="#bd93f9" type="primary" @click="handlePersonQuery"
                :disabled="isLoading">查询</el-button>
            </el-form-item>
          </el-form>
        </div>
      </el-tab-pane>

      <!-- 2. 战役战斗查询 -->
      <el-tab-pane name="battle">
        <template #label>
          <span class="custom-tabs-label">
            <span>战役战斗</span>
          </span>
        </template>
        <div style="max-height: 400px">
          <el-form :model="battleForm" label-width="auto" style="max-width: 300px">
            <el-form-item label="名称:">
              <el-input v-model="battleForm.name" placeholder="请输入战役战斗的名称" />
            </el-form-item>
            <el-form-item>
              <el-button style="width: 100%;" type="primary" @click="handleBattleQuery"
                :disabled="isLoading">查询</el-button>
            </el-form-item>
          </el-form>
        </div>
      </el-tab-pane>

      <!-- 快速分类 -->
      <el-tab-pane name="quick">
        <template #label>
          <span class="custom-tabs-label">
            <span>快速分类</span>
          </span>
        </template>
        <div>
          <h4 style="margin-top: 0; margin-bottom: 5px; font-size: 14px;">人物</h4>
          <div class="quick-tabs-btn-container" >
            <el-button class="quick-tabs-btn"   
              @click="handleQuickQuery('person_category', '新四军第五师前辈')" :disabled="isLoading">
              新四军第五师前辈
            </el-button>
            <el-button class="quick-tabs-btn" 
              @click="handleQuickQuery('person_category', '百岁诞辰前辈')" :disabled="isLoading">
              百岁诞辰前辈
            </el-button>
            <el-button class="quick-tabs-btn"
              @click="handleQuickQuery('person_category', '九公山纪念馆')" :disabled="isLoading">
              九公山纪念馆
            </el-button>
          </div>


          <h4 style="margin-top: 5px; margin-bottom: 5px; font-size: 14px;">战役战斗</h4>
          <div class="quick-tabs-btn-container" >
            <el-button class="quick-tabs-btn" 
              @click="handleQuickQuery('event_category', '参加的战役战斗')" :disabled="isLoading">
              参加的战役战斗
            </el-button>
            <el-button class="quick-tabs-btn" 
              @click="handleQuickQuery('event_category', '战役战斗')" :disabled="isLoading">
              战役战斗
            </el-button>
          </div>
        </div>
      </el-tab-pane>

      <!-- 3. 自定义查询  -->
      <el-tab-pane name="query">
        <template #label>
          <span class="custom-tabs-label">
            <span>查询</span>
          </span>
        </template>
        <el-input type="textarea" :rows="5" placeholder="输入 Cypher 查询语句..." v-model="customCypher"></el-input>
        <el-button color="#bd93f9" type="primary" @click="emit('run-query', customCypher)" :disabled="isLoading"
          style="width: 100%; margin-top: 10px;">
          执行查询
        </el-button>
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue';
import { ElMessage } from 'element-plus';

// --- Props & Emits ---
const props = defineProps({
  isLoading: Boolean,
  initialQuery: String,
  totalNodes: { type: Number, default: 0 },
  totalPersonNodes: { type: Number, default: 0 },
  totalBattleNodes: { type: Number, default: 0 },
  totalEventNodes: { type: Number, default: 0 },
  totalEdges: { type: Number, default: 0 },
  totalComradeEdges: { type: Number, default: 0 },
  totalParticipatedEdges: { type: Number, default: 0 },
  totalFamilyEdges: { type: Number, default: 0 },
});

const emit = defineEmits(['run-query']);
const activeName = ref('person'); // tab默认选中

// --- State ---
// 自定义查询的 v-model
const customCypher = ref(props.initialQuery);

// 合并后的人物查询表单数据
const personForm = reactive({
  name: '',
  queryType: 'relationship', // 默认查询类型：人物关系
  hops: '1', // 人物关系的查询深度
  eventTypes: ['教育和工作经历', '参加的战役战斗','战役战斗'], // 生平事件的类型
});

// 战役查询的表单数据
const battleForm = reactive({
  name: '',
});

// 生平事件的下拉选项
const eventTypeOptions = [
  { label: '教育和工作经历', value: '教育和工作经历' },
  { label: '参加的战役战斗', value: '参加的战役战斗' },
  { label: '战役战斗', value: '战役战斗' },
];

// --- Methods ---
// 处理人物查询（包含人物关系和生平事件）
function handlePersonQuery() {
  if (!personForm.name) {
    ElMessage.error('请输入人物姓名!');
    return;
  }

  if (personForm.queryType === 'relationship') {
    let cypher = '';
    
    if (personForm.hops === '1') {
      // 直接关系查询(保持原有逻辑)
      cypher = `// 1. 获取所有相关的节点和边 (路径长度 1)
MATCH path=(p:Person)-[*1..1]-(q:Person)
WHERE p.name CONTAINS "${personForm.name}" OR p.aliases CONTAINS "${personForm.name}" OR "${personForm.name}" IN p.aliases
UNWIND relationships(path) AS rel
RETURN DISTINCT startNode(rel) AS source,
                endNode(rel) AS target,
                rel AS relationship,
                labels(startNode(rel)) AS sourceLabels,
                labels(endNode(rel)) AS targetLabels

UNION ALL

// 2. 获取所有符合模糊查询条件的 Person 节点自身(作为"孤立"节点处理)
MATCH (p:Person)
WHERE p.name CONTAINS "${personForm.name}" OR p.aliases CONTAINS "${personForm.name}" OR "${personForm.name}" IN p.aliases
AND NOT EXISTS { MATCH (p)-[*1..1]-(:Person) }
RETURN p AS source,
       p AS target,
       NULL AS relationship,
       labels(p) AS sourceLabels,
       labels(p) AS targetLabels`;
    } else if (personForm.hops === '2') {
      // 推断战友关系查询
      cypher = `// 1. 查询推断的战友关系
MATCH (p:Person)-[r:INFERRED_COMRADE_WITH]->(p2:Person)
WHERE p.name CONTAINS "${personForm.name}" OR p.aliases CONTAINS "${personForm.name}" OR "${personForm.name}" IN p.aliases
RETURN DISTINCT p AS source,
                p2 AS target,
                r AS relationship,
                labels(p) AS sourceLabels,
                labels(p2) AS targetLabels

UNION ALL

// 2. 查询共同的事件节点及其与查询人物的关系
MATCH (p:Person)-[:INFERRED_COMRADE_WITH]->(p2:Person)
WHERE p.name CONTAINS "${personForm.name}" OR p.aliases CONTAINS "${personForm.name}" OR "${personForm.name}" IN p.aliases
MATCH (p)-[r1]->(e:Event)<-[r2]-(p2)
RETURN DISTINCT p AS source,
                e AS target,
                r1 AS relationship,
                labels(p) AS sourceLabels,
                labels(e) AS targetLabels

UNION ALL

// 3. 查询共同的事件节点及其与战友的关系
MATCH (p:Person)-[:INFERRED_COMRADE_WITH]->(p2:Person)
WHERE p.name CONTAINS "${personForm.name}" OR p.aliases CONTAINS "${personForm.name}" OR "${personForm.name}" IN p.aliases
MATCH (p)-[r1]->(e:Event)<-[r2]-(p2)
RETURN DISTINCT p2 AS source,
                e AS target,
                r2 AS relationship,
                labels(p2) AS sourceLabels,
                labels(e) AS targetLabels

UNION ALL

// 4. 获取查询人物自身节点(如果没有任何关系)
MATCH (p:Person)
WHERE p.name CONTAINS "${personForm.name}" OR p.aliases CONTAINS "${personForm.name}" OR "${personForm.name}" IN p.aliases
  AND NOT EXISTS { MATCH (p)-[:INFERRED_COMRADE_WITH]->(:Person) }
RETURN p AS source,
       p AS target,
       NULL AS relationship,
       labels(p) AS sourceLabels,
       labels(p) AS targetLabels`;
    }
    
    emit('run-query', cypher);
  } else if (personForm.queryType === 'event') {
    // 生平事件查询逻辑
    if (personForm.eventTypes.length === 0) {
      ElMessage.error('请至少选择一个事件类型！');
      return;
    }

    let query = `MATCH (p:Person) WHERE p.name CONTAINS "${personForm.name}" OR p.aliases CONTAINS "${personForm.name}" OR "${personForm.name}" IN p.aliases
`;
    const optionalMatches = [];
    const relAliases = [];

    personForm.eventTypes.forEach((eventType, index) => {
      const relVar = `r${index}`;
      const nodeVar = `n${index}`;
      optionalMatches.push(
        `OPTIONAL MATCH (p)-[${relVar}]-(${nodeVar}:Event {category:'${eventType}'})`
      );
      relAliases.push(relVar);
    });

    const cypher = `
    ${query}
    ${optionalMatches.join('\n')}
    WITH p, ${relAliases.join(', ')}
    UNWIND [${relAliases.join(', ')}] AS rel
    WITH DISTINCT startNode(rel) AS source, endNode(rel) AS target, rel,
         labels(startNode(rel)) AS sourceLabels,
         labels(endNode(rel)) AS targetLabels
    RETURN source, target, rel AS relationship, sourceLabels, targetLabels
  `;

    emit('run-query', cypher);
    console.log('finalQuery:', cypher);
  }
}

// 处理战役查询
function handleBattleQuery() {
  if (!battleForm.name) {
    ElMessage.error('请输入战役名称！');
    return;
  }

  // const cypher = `
  //   MATCH path=(b:Event {name: "${battleForm.name}"})-[r]-(n)
  //   UNWIND relationships(path) AS rel
  //   RETURN DISTINCT startNode(rel) AS source,
  //           endNode(rel) AS target,
  //           rel AS relationship,
  //          labels(startNode(rel)) AS sourceLabels,
  //          labels(endNode(rel)) AS targetLabels
  // `;

  // const cypher = `
  //   MATCH path=(b:Event)-[r]-(n)
  //   WHERE b.name CONTAINS "${battleForm.name}"
  //   UNWIND relationships(path) AS rel
  //   RETURN DISTINCT startNode(rel) AS source,
  //           endNode(rel) AS target,
  //           rel AS relationship,
  //          labels(startNode(rel)) AS sourceLabels,
  //          labels(endNode(rel)) AS targetLabels
  // `;
  const cypher = `// 1. 获取所有相关的节点和边
          MATCH (b:Event)-[r]-(n)
          WHERE b.name CONTAINS "${battleForm.name}"
          RETURN DISTINCT startNode(r) AS source,
                          endNode(r) AS target,
                          r AS relationship,
                          labels(startNode(r)) AS sourceLabels,
                          labels(endNode(r)) AS targetLabels

            UNION ALL

          // 2. 获取所有符合条件的 Event 节点自身（作为"孤立"的边处理）
              MATCH (b:Event)
              WHERE b.name CONTAINS "${battleForm.name}"
              // 过滤掉那些已经在第一部分被包含的节点（它们至少有一条边）
              // 如果您想完全避免重复，这一步是必要的，但如果数据量大，可能会增加开销
              AND NOT EXISTS { MATCH (b)--() }
              RETURN b AS source,
                b AS target,
                NULL AS relationship, // 关系为空，表示它是一个孤立的节点记录
                labels(b) AS sourceLabels,
                labels(b) AS targetLabels
                `


  emit('run-query', cypher);
}


// 处理快速查询
function handleQuickQuery(type, value) {
  let cypher = '';

  if (type === 'person_category') {
    // 人物类别查询
    cypher = `
      MATCH (n:Person) 
      WHERE "${value}" IN n.person_category OR n.person_category CONTAINS "${value}"
      RETURN n
      `;
  } else if (type === 'event_category') {
    // 事件类别查询
    // 这里使用 UNION ALL 确保返回的节点有一个 'relationship' 字段，即使它是 NULL
    // cypher = `// 获取所有 Event 节点及其可能的关系
    //         MATCH (e:Event)
    //         WHERE e.category = '${value}'
    //         OPTIONAL MATCH (e)-[r]-(n)
    //         RETURN 
    //           e AS source,
    //           COALESCE(n, e) AS target,  // 如果没有关联节点，就返回自身
    //           r AS relationship,
    //           labels(e) AS sourceLabels,
    //           COALESCE(labels(n), labels(e)) AS targetLabels`;
    
    
   cypher =  `
      // 1. 获取所有符合条件的 Event 节点自身
      MATCH (n:Event) 
      WHERE n.category = '${value}' 
      RETURN n AS source,
            n AS target,
            NULL AS relationship, // 关系为空，表示它是一个孤立的节点记录
            labels(n) AS sourceLabels,
            labels(n) AS targetLabels

      // UNION ALL

      // // 2. 获取这些 Event 节点及其直接相连的节点和边
      // MATCH (e:Event)-[r]-(n)
      // WHERE e.category = '${value}'
      // RETURN DISTINCT startNode(r) AS source,
      //                 endNode(r) AS target,
      //                 r AS relationship,
      //                 labels(startNode(r)) AS sourceLabels,
      //                 labels(endNode(r)) AS targetLabels
      `;
  }

  if (cypher) {
    emit('run-query', cypher);
  } else {
    ElMessage.error('无效的快速查询！');
  }
}

</script>

<style scoped>
.query-panel-container {
  padding: 0px 0;
  border-bottom: 0px solid var(--border-color);
}

.demo-tabs>.el-tabs__content {
  padding: 20px;
  color: #6b778c;
}

.custom-tabs-label {
  display: flex;
  align-items: center;
  gap: 4px;
}

.el-form-item {
  margin-bottom: 18px;
}

.el-tabs--border-card {
  border: 0px;
  border-bottom: 1px solid var(--border-color);
  background-color: var(--bg-secondary);
}




:deep(.el-tabs--border-card>.el-tabs__header .el-tabs__item.is-active) {
  color: var(--text-secondary) !important;
}

:deep(.el-tabs--border-card>.el-tabs__header .el-tabs__item:not(.is-disabled):hover) {
  color: var(--text-secondary) !important;
}

.el-button--primary {
  background-color: var(--text-secondary) !important;
  border-color: var(--text-secondary) !important;
  color: var(--bg-primary) !important;
}


:deep(.el-tabs--border-card>.el-tabs__header) {
  background-color: var(--bg-secondary) !important;
}

.quick-tabs-btn-container{
  display: flex;
  flex-direction: row;
  gap: 8px;
  flex-wrap: wrap;
}

.quick-tabs-btn {
  white-space: normal;
  font-size: 12px;
  margin: 0px;
}
</style>