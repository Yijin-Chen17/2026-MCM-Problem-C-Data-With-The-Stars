# 美国版《与星共舞》第 1–34 季晋级和淘汰规则

## 赛题要做哪两遍

| 要回答的问题 | 实际做法 |
|---|---|
| 估计观众投票 | 用各季的基准赛制解释当时的晋级与淘汰。规则不明时注明采用的假设，已查明的跨周、退赛和特别淘汰规则单独处理。题目还要求报告与历史结果的一致性和估计的不确定性。 |
| 比较两种办法 | 对每一季，用同一组估计观众票分别跑一次排名法和一次百分比法。做逐周比较时，两次固定选手和评委分，单独比较加上评委救人会改变什么。 |
| 提出建议 | 根据比较解释哪种方法更偏向观众，以及应否保留评委救人。题目另要求提出并论证一种新的打分制度。 |

依据[赛题原文](https://www.contest.comap.org/undergraduate/contests/mcm/contests/2026/problems/2026_MCM_Problem_C.pdf)第 2 页和第 4–5 页。以第 5 季为例，估票时用该季的百分比法，比较时用同一组估计票再分别跑两种算法。评委救人是一层单独的决定，比较合并公式时先固定这一层，再考察打开或关闭救人的影响。估计票数的模型结构可以跨季复用。

## 正常轮次怎么算

- **排名法**。评委分数和观众票数各排一次，第一名记为 1，两项名次相加。名次和最大的一组处于末位。第 34 季制作人的说法采用等价的积分方向，第一组拿最多积分，合计最少的一组出局。该访谈还说明综合排名积分相同，由观众票较少的一组出局。历史上评委分本身并列时如何赋排名积分，仍按来源或显式假设处理。[赛题附录](../2026_MCM_Problem_C.pdf) · [第 34 季制作人访谈报道](https://ew.com/dwts-producer-reveals-how-scores-and-votes-are-calculated-11857082)
- **百分比法**。评委分除以本轮所有参赛组选手的评委分总和，观众票除以本轮观众总票。题目把两个占比直接相加，合计最少的一组出局。[赛题附录](../2026_MCM_Problem_C.pdf) · [Collins 等对英美节目的规则梳理](https://irep.ntu.ac.uk/id/eprint/35773/1/13303_Collins.pdf#page=3)
- **晋级与评委救人**。普通单淘汰中，末位出局，其他组进入下一轮。救人轮先用综合成绩筛出末两组，再由评委表决送走其中一组，实际出局者只需要落在综合末两名。部分双淘汰先送走综合末位，评委再从另外两组中选择。按各期已确认的顺序处理。[第 28 季首轮报道](https://www.etonline.com/dancing-with-the-stars-a-complete-guide-to-the-new-ballroom-rules-132474) · [评委救人与取消时间](https://www.tvline.com/news/dancing-with-the-stars-judges-save-eliminated-rule-change-explained-1235168027/)
- **决赛**。按题目用综合成绩产生名次。一些赛季半决赛的分数和票也会带入，另一些决赛分两晚并分阶段公布名次。CSV 的名次标签用于观察最终结果，单靠标签无法确定每阶段的参赛名单和分母。[赛题第 1 页](../2026_MCM_Problem_C.pdf) · [ABC 第 32 季半决赛报道](https://abcnews.com/GMA/Culture/dancing-stars-recap-semifinals-end-shocking-twist/story?id=105237554)

## 逐季核查

合并方法列优先采用赛题口径。第 1、2 季排名法，第 3–27 季百分比法，都来自附录。第 28–33 季采用排名法是赛题的基准假设，公开资料无法确认准确切换点。第 34 季有当季制作人访谈支持排名法。第 28–31 季的救人与第 32 季起取消救人属于独立的规则变化。第 8、9、14 季部分加赛也影响淘汰，具体机制见表。[赛题第 1、4–5 页](../2026_MCM_Problem_C.pdf) · [制作人访谈报道](https://ew.com/dwts-producer-reveals-how-scores-and-votes-are-calculated-11857082) · [第 32 季取消救人](https://www.tvline.com/news/dancing-with-the-stars-judges-save-eliminated-rule-change-explained-1235168027/)

“首个淘汰标记”和“多人标记”直接读[赛题 CSV](../../src/dataset/2026_MCM_Problem_C_Data.csv)的 `Eliminated Week X`，反映数据里的周次和人数。多条同周标记可能来自同一轮，也可能来自两晚不同轮次。用名次标签收尾的出局及 `Withdrew` 另计。每季链接可用来核对节目时间、评分表和特别赛制。来源未给出完整计票公式或投票窗口时，表中保留这一不确定性。

| 赛季 | 合并方法 | 常规淘汰机制 | CSV 首个淘汰标记 | CSV 多人标记（周：人数） | 已查到的安排与建模时要留意的差异 |
|---:|---|---|---:|---|---|
| 1 | 排名法 | 综合末位出局 | 2 | — | 同期报道记载常规淘汰用上一周观众排名与当周评委排名。正式决赛也有特殊安排，9 月重赛完全由观众决定，赛题保留的是 7 月正式结果。[同期规则报道](https://www.realitytvworld.com/index/articles/story.php?s=3633) · [重赛报道](https://www.latimes.com/archives/la-xpm-2005-sep-24-et-quick24.1-story.html) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_1) |
| 2 | 排名法 | 综合末位出局 | 1 | — | 设立独立结果节目，普通出局在结果节目公布。排名法有赛题附录和历史资料支持。[第 2 季格式变更报道](https://www.realitytvworld.com/index/articles/story.php?s=3633) · [历史教学资料](https://www.readkong.com/page/teaching-statistics-analyzing-voting-data-from-dancing-7455606) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_2) |
| 3 | 百分比法 | 综合末位出局 | 1 | — | 第 6 周因 Sara Evans 退赛取消淘汰，评委分顺延到第 7 周。另有资料称当季观众权重为 25%，与赛题等权有冲突，未找到可靠的一手规则确认权重。[当季评分表与赛况](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_3) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_3) |
| 4 | 百分比法 | 综合末位出局 | 2 | — | 首周无人出局，第二周才开始淘汰。周一表演、周二公布。[当季节目安排](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_4) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_4) |
| 5 | 百分比法 | 综合末位出局 | 1 | — | 附录用第 9 周 Jennie Garth 出局示范了百分比法。表内票数为 COMAP 构造的算例。[赛题 PDF 第 4–5 页](../2026_MCM_Problem_C.pdf) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_5) |
| 6 | 百分比法 | 综合末位出局 | 2 | 2：2 | 首轮结果在第 2 周公布，两组选手同时出局。单人淘汰公式只能用于普通轮次。[首轮结果报道](https://www.cbsnews.com/news/dancing-with-the-stars-boots-first-two/) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_6) |
| 7 | 百分比法 | 综合末位出局 | 1 | 1：2 | 第 3 周 Misty May-Treanor 退赛后取消额外淘汰，第 3 周分数顺延至第 4 周。[当季第 3 周赛况](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_7#Week_3) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_7) |
| 8 | 百分比法 | 综合末位出局 | 2 | 4：2 | 有些周先找综合末两组，再进行加赛。第 2 周是用前两周评分和观众票找末两组，然后以加赛新评分与已有观众票决定出局。[当期机制报道](https://www.realitytvworld.com/news/belinda-carlisle-not-sad-about-her-dancing-with-stars-ouster-8642.php) · [当季赛况](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_8) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_8) |
| 9 | 百分比法 | 综合末位出局 | 1 | 1：2、6：2、7：2 | 第 3 周退赛和投票淘汰同时发生。第 6、7 周双淘汰先淘汰综合末位，下一组由另两组加赛决定。[ABC 第 6 周报道](https://abcnews.com/amp/GMA/FallConcert/melissa-joan-hart-louie-vito-off-dancing-stars/story?id=8930600) · [当季赛况](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_9) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_9) |
| 10 | 百分比法 | 综合末位出局 | 2 | — | 首轮综合前两周评委分，第 2 周结果节目淘汰 Shannen Doherty。[首场淘汰报道](https://www.cbsnews.com/news/dancing-with-the-stars-fans-dump-doherty/) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_10) |
| 11 | 百分比法 | 综合末位出局 | 1 | — | ABC 当期报道明确说明观众票占综合成绩的一半。半决赛 Brandy 出局、Bristol Palin 晋级，仅从评委分数无法推出这项结果。[ABC 决赛报道](https://abcnews.com/amp/Entertainment/dancing-with-the-stars-jennifer-grey-wins-title-kyle-massey-bristol-palin/story?id=12222938) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_11) |
| 12 | 百分比法 | 综合末位出局 | 2 | — | 第 9 周 Chelsea Kane 赢得额外 15 分，直接影响晋级所用评委成绩。[半决赛回顾](https://www.assignmentx.com/2011/tv-review-dancing-with-the-stars-season-12-week-9-semi-finals/) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_12) |
| 13 | 百分比法 | 综合末位出局 | 1 | — | 首周表演次日公布结果，合计评分和观众票后 Metta World Peace 出局。[ABC 第 1 周报道](https://abcnews.com/blogs/entertainment/2011/09/ron-artest-is-first-celeb-booted-from-dancing-with-the-stars-season-13) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_13) |
| 14 | 百分比法 | 综合末位出局 | 2 | 8：2 | 第 2 周合入首周分数。第 5–7 周综合成绩末两组同场加赛，评委直接决定谁出局。第 8 周双淘汰取消加赛。[ABC 首播](https://abcnews.com/blogs/entertainment/2012/03/dancing-with-the-stars-season-14-premiere-jaleel-white-and-katherine-jenkins-shine) · [ABC 加赛规则](https://abcnews.com/blogs/entertainment/2012/04/dancing-with-the-stars-season-14-william-levy-and-katherine-jenkins-heat-up-the-dance-floor-in-week-5/) · [ABC 第 8 周](https://abcnews.com/blogs/entertainment/2012/05/dancing-with-the-stars-melissa-gilbert-and-roshon-fegan-voted-off-in-week-8-of-season-14) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_14) |
| 15 | 百分比法 | 综合末位出局 | 1 | 3：2、8：2、9：2 | 有半分评分。第 5、7 周不淘汰，第 3、8、9 周各有两组出局。跨周累计与两晚赛况按各期核对。[当季赛况](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_15) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_15) |
| 16 | 百分比法 | 综合末位出局 | 3 | — | 第 2 周 Dorothy Hamill 在结果节目宣布退赛，取消当期额外淘汰。[ABC 当期报道](https://abcnews.com/blogs/entertainment/2013/03/dancing-with-the-stars-dorothy-hamill-withdraws-due-to-injury-in-week-2-of-season-16) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_16) |
| 17 | 百分比法 | 综合末位出局 | 2 | — | 取消独立结果节目，常规轮次用当周评委分与上一轮观众票。第 6 周因投票号码错误取消淘汰，需单列。[当季计票与第 6 周赛况](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_17) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_17) |
| 18 | 百分比法 | 综合末位出局 | 2 | 2：2 | 第 2 周双淘汰使用第 1 周的评委分和观众票，两位出局者是 Diana Nyad 和 Sean Avery。第 3 周 Billy Dee Williams 退赛，无额外淘汰。[ABC 首轮报道](https://abcnews.com/blogs/entertainment/2014/03/dancing-with-the-stars-sean-avery-diana-nyad-exit-in-1st-season-18-elimination) · [既有核查](data-review.md) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_18) |
| 19 | 百分比法 | 综合末位出局 | 1 | — | 第 5 周换搭档，不淘汰。另有为评委分加分的舞蹈对决。[当季赛况](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_19) · [对决当期报道](https://time.com/3555609/dancing-with-the-stars-watch-dynamic-duos-and-a-dance-off/) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_19) |
| 20 | 百分比法 | 综合末位出局 | 2 | 8：2 | 第 8 周表演次日以双淘汰决定半决赛名单。涉及不同计分轮时，应核对节目分数和 CSV 对应关系。[CBS 当期报道](https://www.cbsnews.com/news/dwts-season-20-week-8-heats-up-with-passionate-performances/) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_20) |
| 21 | 百分比法 | 综合末位出局 | 2 | 2：2 | 第 3 周退赛后无额外淘汰，第 9 周淘汰公布后另有人退赛。部分舞蹈对决有单独的观众投票和奖励分。[既有核查](data-review.md) · [当季赛况](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_21) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_21) |
| 22 | 百分比法 | 综合末位出局 | 2 | 7：2、9：2 | 第 5 周换搭档，不淘汰。第 7、9 周在 CSV 中各有两条淘汰记录。[当季赛况](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_22) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_22) |
| 23 | 百分比法 | 综合末位出局 | 2 | 4：2 | 第 5 周不淘汰。第 4 周在 CSV 中为双淘汰，部分舞蹈对决中的观众票用于奖金分。[当季赛况](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_23) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_23) |
| 24 | 百分比法 | 综合末位出局 | 2 | 7：2 | 第 7 周较低分的六组参加对决，再公布两组淘汰。对决加分与当轮淘汰的计票需要分别记录。[当期节目回顾](https://www.assignmentx.com/2017/tv-review-dancing-with-the-stars-season-24-week-7-movie-night-ends-with-double-elimination/) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_24) |
| 25 | 百分比法 | 综合末位出局 | 2 | 2：2、7：2 | 第 3 周取消淘汰。CSV 第 2、7 周各记录两组出局，同周多条记录本身无法确认共用同一票池。[当季赛况](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_25) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_25) |
| 26 | 百分比法 | 综合末位出局 | 1 | 1：2、2：2、3：3 | 四周运动员特辑。首周用当晚现场投票与评委分淘汰两组。第二周节目说明包含上一周过夜投票，第 3 周 CSV 记录三组出局。[首周投票报道](https://www.justjaredjr.com/2018/04/24/dancing-with-the-stars-season-26-all-athletes-heres-how-the-voting-will-actually-work/) · [节目指南](https://www.tvguide.com/tvshows/dancing-with-the-stars/episodes-season-26/1030036270/) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_26) |
| 27 | 百分比法 | 综合末位出局 | 1 | 7：2、8：2 | 首周为两晚，第一晚评分和观众票、第二晚评分和额外实时票参与首次淘汰，不能压成一次同周观众票。[首周投票规则](https://www.tvinsider.com/717950/dancing-with-the-stars-season-27-voting-phone-numbers/) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_27) |
| 28 | 排名法（赛题假设） | 末两组由评委二选一 | 2 | — | 首周不计观众票，第 2 周用前两周评分和第 2 周现场票，评委从末两组选择。第 3 周 Ray Lewis 退赛，第 5 周不淘汰。[首轮投票](https://www.realitytvworld.com/news/dancing-with-stars-use-new-viewer-voting-system-for-this-fall-season-26456.php) · [评委救人报道](https://www.etonline.com/dancing-with-the-stars-a-complete-guide-to-the-new-ballroom-rules-132474) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_28) |
| 29 | 排名法（赛题假设） | 末两组由评委二选一 | 2 | 10：2 | 首周评委分带入第 2 周，第 2 周首次接受现场投票。第 8 周退赛把原定双淘汰改为一组投票出局。[节目首播资料](https://www.youtube.com/watch?v=0Pe6B81m73E) · [既有核查](data-review.md) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_29) |
| 30 | 排名法（赛题假设） | 末两组由评委二选一 | 2 | 4：2、8：2、9：2 | 与第 28、29 季不同，首周已有观众票，前两周的评委分和观众票合并。四位评委救人表决打平时首席评委一票决定。[ABC 首播公告](https://www.detpress.com/storage/uploads/C0/04/C004E271-3B82-4D98-0399-6290ECB6ED37/press-release-11-1220695.pdf) · [当季救人机制](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_30) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_30) |
| 31 | 排名法（赛题假设） | 末两组由评委二选一 | 1 | 8：2、9：2 | 首周当晚投票并淘汰，评委救下一组。第 5 周为两个晚上，Selma Blair 第一晚退赛。[首播淘汰报道](https://www.thewrap.com/dancing-with-the-stars-week-1-elimination-disney-plus/) · [既有核查](data-review.md) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_31) |
| 32 | 排名法（赛题假设） | 综合末位出局 | 1 | — | 取消评委救人。第 10 周半决赛无人出局，评分和观众票带入第 11 周决赛，五组全部晋级。[取消救人报道](https://www.tvline.com/news/dancing-with-the-stars-judges-save-eliminated-rule-change-explained-1235168027/) · [ABC 半决赛报道](https://abcnews.com/GMA/Culture/dancing-stars-recap-semifinals-end-shocking-twist/story?id=105237554) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_32) |
| 33 | 排名法（赛题假设） | 综合末位出局 | 2 | 2：2、3：2 | 首周分数带到第 2 周，第 2 周双淘汰。第 3 周为两晚，首晚分数带入次晚。半决赛五组全晋级，分数带入决赛。[第 2 周报道](https://www.tvline.com/lists/dancing-with-the-stars-recap-double-elimination-results-week-2/) · [当季赛况](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_33) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_33) |
| 34 | 排名法 | 综合末位出局 | 2 | 2：2 | 首周两位评委。前两周评分和观众投票合并，第 2 周双淘汰。制作人在当季访谈确认使用排名积分，综合分平局时观众票较少者出局。[ABC 首播公告](https://www.detpress.com/storage/uploads/C6/66/C666039C-8947-B9A7-F1EC-C380A843610C/press-release-11-1444060.pdf) · [制作人访谈报道](https://ew.com/dwts-producer-reveals-how-scores-and-votes-are-calculated-11857082) [当季比赛记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_34) |

## 现有数据怎样用于估票

1. 以同一次淘汰决定为单位，分别记录公布周、参加比较的选手、评委分来自哪些周、观众票来自哪些周，以及是否有评委救人。分数顺延和票数顺延应分别记录，例如第 29 季首轮只顺延评分，第 30 季首轮两者都顺延。
2. 普通单淘汰给模型一条末位约束。救人轮只要求出局者进末两组。无淘汰和单纯退赛不给票数添加淘汰约束。多阶段淘汰按每轮已知规则分别约束。规则未确认的轮次另列，避免把暂缺依据的结果硬算成模型失败。
3. 赛题 CSV 中多支舞可能被平均，团队分和奖励也可能已并入。单轮内可用题目处理后的评委分做基准。跨周合并或加赛需要区分原始总分、覆盖的舞蹈场次和投票轮次，不能直接把不同口径的周总分当成节目公式。[赛题第 3 页](../2026_MCM_Problem_C.pdf)
4. 完成估票后，固定各轮输入，对每一季重放排名法与百分比法。若只使用实际参赛名单，得到的是逐轮换规则时谁会出局。要推演改规则后的整季轨迹，需要另行说明已在现实中出局的选手后续评分和票数如何估计。

## 当前预处理

从仓库根目录运行 `python3 src/competition/prepare_weekly_data.py`，生成[选手周表](../../src/dataset/processed/contestant_week.csv)。每行是一季、一周的一位选手，保留原始选手信息、比赛结果和该周各位评委的评分。

原始结果有明确淘汰周时，保留至该周。其余记录保留至最后有正评分的周次。淘汰当周无评分时仍保留该行，便于之后核对实际比赛轮次。

`scoring_method` 只分两个大类。`rank` 为排名法（第 1–2、28–34 季），`percentage` 为百分比法（第 3–27 季）。第 28–33 季沿用赛题假设。上面的特殊场次规则留到后续处理。
