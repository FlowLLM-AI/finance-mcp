import { arrow, flow, group, icon, mid, panel, row, rule, svg, text, wire } from './drawing.mjs'

function guide(title,symbol,description,content,h=396) {
  return svg(960,h,title,description,
    icon(symbol,19,10,40,'accent')+text(75,43,title,'title')+'\n  '+content+
    rule(`M20 ${h-60}H940`)+mid(480,h-21,description,'note'))
}

function step(x,y,w,shape,title,detail,phase,tone='accent') {
  return group(x,y,panel(0,0,w,105,phase,tone)+icon(shape,17,18,30,tone)+
    text(59,42,title,'','start',21)+text(20,80,detail,'note'))
}

function chain(y,steps) {
  return row(steps,([shape,title,detail,tone],i)=>{
    const x = 16 + 332*i
    return step(x,y,264,shape,title,detail,i,tone)+(i<2?arrow(x+266,y+53,55,i,tone):'')
  })
}

function calendar() {
  return guide('When is a release available?','calendar',
    'Use scheduled_day for a planned event and as_of for a past release.',
    chain(78,[['calendar','NBS calendar','Planned time','blue'],['edit','Schedule update','Revised time','blue'],
      ['news','NBS release','Content received']])+
    chain(207,[['calendar','FOMC calendar','US meeting dates','blue'],['clock','Final day','Date precision','blue'],
      ['search','Fed statement','Check separately','amber']]))
}

function embedded() {
  return guide('Who stores the data?','plug',
    'Auto Finance handles its own scheduling, deduplication and cursor updates.',
    mid(153,99,'Application','heading')+mid(480,99,'Collection','heading')+mid(810,99,'Storage','heading')+
    chain(125,[['cli','Finance MCP','Scheduled jobs'],['download','Collect and check','News and market data'],
      ['folder','Local partitions','Workspace resources']])+
    chain(258,[['agent','Auto Finance','Embedded calls','blue'],['code','Shared providers','Fetch in memory','blue'],
      ['store','Host storage','Chosen by the host','blue']]),450)
}

function permissions() {
  return guide('What can I access?','lock',
    'A catalog entry does not guarantee local rows or upstream access.',
    step(15,143,235,'list','Catalog','Configured sources',0)+
    row([['read','Read local','Service permissions','folder','Saved data','Workspace only','accent'],
      ['download','Fetch upstream','Authorized requests','plug','Provider','Keys and quotas','blue']],
    ([shape,name,detail,target,label,info,tone],i)=>{
      const y = 79+130*i
      return flow(`M250 196H277q16 0 16 ${i?16:-16}V${y+53+(i?-16:16)}q0 ${i?16:-16} 16 ${i?16:-16}H330`,i*2,tone)+
        wire(`M323 ${y+46}l7 7-7 7`)+step(338,y,265,shape,name,detail,i*2,tone)+
        arrow(605,y+53,64,i*2+1,tone)+step(677,y,267,target,label,info,i*2+1,tone)
    }))
}

function workspace() {
  return guide('Where did my data go?','folder',
    'Check coverage before retrying a missing partition.',
    panel(15,138,276,112,0)+icon('folder',37,156,34,'accent')+text(84,183,'Workspace','heading')+
    text(39,222,'resource/','code accent strong','start',23)+
    row([['news/','Source and receipt day','JSONL and reader state'],
      ['market/','Dataset and symbol','Parquet and pending gaps'],
      ['tushare/','Market and partition','Independent storage']],
    ([name,first,second],i)=>{
      const y = 98+96*i
      const link = i===1?'M291 194H361':`M291 194h19q16 0 16 ${i?16:-16}v${i?64:-64}q0 ${i?16:-16} 16 ${i?16:-16}h19`
      return flow(link,i+1)+wire(`M354 ${y-7}l7 7-7 7`)+panel(370,y-38,572,78,i+1)+
        icon('folder',390,y-15,32)+text(442,y+8,name,'code accent strong','start',22)+
        text(606,y-4,first,'','start',20)+text(606,y+24,second,'note')
    }),410)
}

function schedules() {
  const daily = [['00:05','BTC daily'],['06:05','Calendars'],['08:05','Daily update'],['08:10','BTC check'],['20:05','Daily retry']]
  return guide('When does it run?','clock',
    'All times use Asia/Shanghai. A scheduled check may return no new data.',
    row([['btc','Every minute','BTC minutes'],['news','Every 5 minutes','News and metal quotes'],
      ['stocks','Market schedules','13 Tushare jobs']],([symbol,name,info],i)=>step(15+i*316,81,296,symbol,name,info,i))+
    text(20,237,'Daily checks','heading')+flow('M23 288H934',3,'blue')+wire('M927 281l7 7-7 7')+
    row(daily,([time,title],i)=>group(90+i*193,288,
      mid(0,-17,time,'code accent strong',22)+wire('M0 -6V6')+mid(0,42,title,'',21))),424)
}

function repair() {
  const steps = [
    ['search','Check coverage','1,439 minutes','12:03 is missing','amber'],
    ['retry','Retry the UTC day','market_download','Merge by open time','blue'],
    ['check','Verify the result','1,440 minutes','Each minute exactly once','accent']
  ]
  // The five marks are a close-up of 12:01–12:05, centered on the missing bar.
  return svg(1120,310,'Repair one missing BTC minute',
    'Retry the UTC day containing 12:03 and verify all 1,440 distinct closed minutes.',
    row(steps,([shape,label,value,detail,tone],i)=>group(12+390*i,16,
      panel(0,0,316,278,i,tone)+icon(shape,21,20,36,tone)+text(73,49,label,'heading','start',24)+
      rule('M20 75H296')+mid(158,116,value,'code strong '+tone,25)+
      row([1,2,3,4,5],minute=>{
        const x = 158 + (minute-3)*54
        const target = minute===3
        const gap = target && i===0
        const shape = gap ? 'fill="none" stroke-dasharray="4 5"' : 'fill="currentColor"'
        return `<path d="M${x-17} 147h34v22h-34z" color="var(--${target?tone:'string'})"
          stroke="currentColor" stroke-width="2" ${shape} opacity="${target?1:.45}"/>`+
          mid(x,202,':0'+minute,target?'code strong '+tone:'code',20)
      })+
      mid(158,250,detail,'note',21)+(i<2 ? arrow(319,139,62,i,tone) : ''))))
}

function snapshots() {
  const snapshots = [
    ['10:02','No history','No receipt yet','clock','amber'],
    ['10:05','Original','Received at 10:03','file','accent'],
    ['10:10','Correction','Received at 10:09','edit','blue']
  ]
  return guide('Replay one CLS headline','news',
    'The publisher posted at 10:00. Each snapshot uses local receipt time (UTC+8).',
    row(snapshots,([stamp,result,detail,symbol,tone],i)=>group(17+i*321,83,
      mid(141,30,'as_of '+stamp,'code strong '+tone,25)+
      arrow(141,41,44,i,tone,true)+panel(0,97,282,156,i,tone)+
      icon(symbol,121,113,40,tone)+mid(141,193,result,'heading')+mid(141,229,detail,'note',22)
    )),425)
}

function history() {
  const steps = [
    ['10:03','Version 1','First received','file','accent'],
    ['10:05','Query cutoff','as_of','search','blue'],
    ['10:09','Version 2','Correction received','edit','amber']
  ]
  const width = 1120
  const gap = (width-28)/steps.length
  const y = 22
  const timeline = row(steps,([stamp,title,info,symbol,tone],i)=>group(14+gap*(i+.5),y,
    mid(0,24,stamp,'code strong '+tone,28)+panel(-32,44,64,64,i,tone)+
    icon(symbol,-19,57,38,tone)+mid(0,145,title,'heading',28)+
    mid(0,177,info,symbol==='search'?'code blue':'note',22)+
    (i<steps.length-1?arrow(34,76,gap-76,i,tone):'')))
  return svg(width,292,'Which version could the agent see at 10:05?',
      'A query at 10:05 sees the first version. The correction arrived four minutes later.',
      timeline+rule('M18 226H1102')+mid(196,270,'Available','accent')+
      mid(560,270,'Use version 1','blue')+mid(924,270,'After the cutoff','amber'))
}

function cursors() {
  return guide('One stream, two readers','news',
    'Each consumer has a position. A correction adds another change.',
    text(25,103,'Consumer','heading')+mid(483,103,'Received changes','heading')+mid(838,103,'Next read','heading')+
    row(['desk','alerts'],(name,i)=>{
      const y = 171+i*108
      const tone = i?'blue':'accent'
      return icon('agent',29,y-20,40,tone)+text(86,y+8,name,'code strong '+tone,24)+
        row(['A','B','C'],(label,j)=>{
          const x = 291+j*158
          const seen = j<2-i
          return (j?flow(`M${x-90} ${y}h90`,i*2+j-1,tone):'')+
            panel(x,y-33,68,66,seen?j+i*2:null,tone)+mid(x+34,y+9,label,'code strong',26)+
            (seen?icon('check',x+49,y-26,15,tone):'')
        })+arrow(675,y,55,i+1,tone)+mid(838,y+8,'Next  →  '+(i?'B':'C'),'code strong '+tone,23)
    }),402)
}

function coverage() {
  return guide('Is this day complete?','stocks',
    'Stock B repeats 09:32 and skips 09:33. Both rows still total five.',
    row([1,2,3,4,5],(n,i)=>mid(238+i*128,110,'09:3'+n,'code string',21))+
    row(['Stock A','Stock B'],(name,i)=>{
      const y = 173+102*i
      return text(19,y+8,name)+row([1,2,3,4,5],(n,j)=>{
        const issue = i && (j===1 || j===2)
        const x = 238+j*128
        return panel(x-55,y-36,110,72,issue?j:null,'amber')+
          mid(x,y+(issue?-3:8),issue?(j===1?2:0):1,issue?'code amber strong':'code accent',25)+
          (issue?mid(x,y+22,j===1?'repeat':'gap','note amber',17):'')
      })+mid(867,y-3,'5 rows','',22)+mid(867,y+24,i?'4 times':'5 times',i?'note amber':'note accent',20)
    }),400)
}

function minuteWindow() {
  // One tick represents six hours. Both highlighted spans contain 1,440 closed minutes.
  const x = tick => 270 + 122 * tick
  const labels = [['UTC day', 'start + end', 'Dec 15 only', 'blue'],
    ['Rolling day', 'days=1', 'Dec 15 and 16', 'accent']]
  return guide('Which 24 hours are in the result?', 'clock',
    'At 06:00 UTC on Dec 16, the last closed minute opened at 05:59.',
    row(['00:00', '06:00', '12:00', '18:00', '00:00', '06:00'], (time, i) =>
      rule(i === 0 ? `M${x(i)} 129V146 M${x(i)} 216V336` :
        i === 5 ? `M${x(i)} 129V250 M${x(i)} 320V336` :
          `M${x(i)} 129V146 M${x(i)} 216V250 M${x(i)} 320V336`) + mid(x(i), 115, time, 'code', 19)) +
    mid(x(1.5), 84, 'Dec 15 UTC', 'string', 21) + mid(x(4.5), 84, 'Dec 16 UTC', 'string', 21) +
    row(labels, ([name, input, detail, tone], i) => {
      const y = 146 + i * 104
      const left = x(i), right = x(i + 4)
      return text(20, y + 25, name, 'heading', 'start', 24) +
        text(20, y + 57, input, 'code ' + tone, 'start', 20) +
        panel(left, y, right - left, 70, null) +
        mid((left + right) / 2, y + 32, detail, tone, 22) +
        `<path d="M${left} ${y + 55}H${right - 5}" stroke="var(--${tone})" stroke-width="4"/>` +
        `<circle cx="${left}" cy="${y + 55}" r="6" fill="var(--${tone})"/>` +
        `<circle cx="${right}" cy="${y + 55}" r="5" stroke="var(--${tone})" stroke-width="3"/>`
    }), 415)
}

function utcDay() {
  return guide('One Shanghai day spans two UTC files','btc',
    'Check both UTC files against the separately downloaded daily bar.',
    text(18,128,'UTC','heading')+text(18,300,'Shanghai','heading','start',23)+
    row([['Dec 18','480 minutes','blue',160,244],['Dec 19','960 minutes','accent',416,488]],
    ([day,count,tone,x,w],i)=>panel(x,81,w,96,i,tone)+mid(x+w/2,119,day,'heading '+tone,24)+
      mid(x+w/2,154,count,'code',21)+`<path d="M${x} 236h${w}" stroke="var(--${tone})" stroke-width="8"/>`)+
    row([['16:00','00:00',160],['00:00','08:00',410],['16:00','24:00',904]],
      ([utc,local,x])=>mid(x,215,utc,'code string',21)+wire(`M${x} 224v25`)+mid(x,272,local,'code',21))+
    wire('M160 292v2q0 14 14 14h344q14 0 14 14q0-14 14-14h344q14 0 14-14v-2')+
    mid(532,359,'Dec 19 in Shanghai  ·  1,440 minutes','accent'),449)
}

export function guides() {
  return {
    calendar:calendar(), coverage:coverage(), embedded:embedded(), permissions:permissions(),
    schedules:schedules(), workspace:workspace(), 'utc-day':utcDay(), 'minute-window':minuteWindow(),
    'news-cursor':cursors(),
    'news-history':snapshots(), 'readme-skill':history(), 'readme-repair':repair()
  }
}
