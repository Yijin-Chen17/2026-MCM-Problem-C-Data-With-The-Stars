# 数据待核查任务

以下为待做任务；在查证前保留原始数据，不推测缺失评分或投票结果。核查时记录证据来源和处理决定。

| 状态 | 任务 | 待核查内容 |
|---|---|---|
| ☑ | 第 18 季 Diana Nyad 淘汰周无评分 | 结果为第 2 周淘汰，但第 2 周评分为 0；查证比赛与公布结果的时间，以及原始数据的记录方式。 |
| ☑ | 10 位退赛选手 | 检查最后有评分的周次、具体退赛周，以及同周是否还有选手因投票淘汰；无法确认时保留未知。 |
| ☐ | 超过 10 的评分 | 列出涉及赛季、周次和选手；查明加分、平均分处理方式。核查前保留原值。 |
| ☑ | 第 34 季第 1 周评委人数 | 数据只有两个评委序号出现正分，核实实际赛制或数据记录情况，再决定跨周比较方式。 |

## Response
### 第 18 季 Diana Nyad 淘汰周无评分

**结论：** 第 2 周的 0 对应没有获得评委评分，并非需要补出的零分。Diana Nyad 和舞伴 Henry Byalikov 在第 2 周节目中、正式竞赛表演之前就被宣布淘汰；两人随后表演了准备好的舞蹈，但没有获得评委评分。[Assignment X 当期回顾](https://www.assignmentx.com/2014/dancing-with-the-stars-season-18-recap-double-elimination-diana-nyad-and-sean-avery-are-out/)；[第 18 季赛况及评分表](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_18)。

**时间与依据：** 2014 年 3 月 17 日首播周没有淘汰；3 月 24 日第 2 期宣布双人淘汰，Nyad 和 Sean Avery 离开。ABC News 报道这两人的结果依据首播周的评委评分和观众投票。Nyad 第 1 周得分为 6、6、6，总分 18。[ABC News 当期报道](https://abcnews.com/blogs/entertainment/2014/03/dancing-with-the-stars-sean-avery-diana-nyad-exit-in-1st-season-18-elimination)；[第 18 季评分表](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_18)。
### 10 位退赛选手

**结论：** 退赛不是普通的投票淘汰；各赛季对当期是否继续淘汰另一人、分数是否顺延的处理不同。以下“最后评分周”来自题目 CSV；“退赛时点”依据下列赛季记录，不将退赛时点简单等同于最后评分周。

| 赛季 | 选手 | CSV 最后评分周 | 退赛时点及其他淘汰情况 |
|---:|---|---:|---|
| 3 | Sara Evans | 5 | 第 5 周后、10 月 12 日宣布退赛；第 6 周没有额外淘汰，分数顺延至第 7 周。[赛季记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_3) |
| 7 | Misty May-Treanor | 2 | 第 3 周宣布受伤退赛；第 3 周无额外淘汰，评分顺延至第 4 周。[赛季记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_7) |
| 9 | Tom DeLay | 3 | 第 3 周退赛；Debi Mazar 同期仍被淘汰。[赛季记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_9) |
| 16 | Dorothy Hamill | 2 | 第 2 周结果节目宣布退赛，原本处于危险区的选手留赛，没有额外淘汰。[ABC News](https://abcnews.com/blogs/entertainment/2013/03/dancing-with-the-stars-dorothy-hamill-withdraws-due-to-injury-in-week-2-of-season-16)；[CBS News](https://www.cbsnews.com/news/dancing-with-the-stars-who-went-home-first/) |
| 18 | Billy Dee Williams | 2 | 第 3 周节目开始时宣布因伤退赛，当期无额外淘汰。[赛季记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_18) |
| 21 | Kim Zolciak-Biermann | 2 | 第 3 周因健康原因退赛，当期无额外淘汰。[赛季记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_21) |
| 21 | Tamar Braxton | 9 | 第 9 周节目结束后、11 月 11 日宣布退赛；Alexa PenaVega 已在 11 月 9 日第 9 周节目淘汰。第 10 周半决赛没有再淘汰。[ABC News](https://abcnews.com/amp/Entertainment/blood-clots-tamar-braxton-quit-dancing-stars/story?id=35128390)；[赛季记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_21) |
| 28 | Ray Lewis | 2 | 第 3 周节目开始时宣布因伤退赛，当期无额外淘汰。[赛季记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_28) |
| 29 | Jeannie Mai | 7 | 第 8 周节目之前因病退赛；原定双淘汰改为另淘汰一人 Chrishell Stause。[赛季记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_29) |
| 31 | Selma Blair | 5 | 第 5 周第一晚宣布退赛并表演告别舞；该晚没有额外淘汰。第 5 周还有第二晚节目，建模时应区分两晚。[TVLine](https://www.tvline.com/news/dancing-with-the-stars-selma-blair-leaving-season-31-multiple-sclerosis-1234887919/) |

**数据处理建议：** 保留 `Withdrew` 及原始分数，单独记录退赛时间、结果宣布时间、其他淘汰和可能的分数顺延；不能仅凭退赛构造观众票数约束。第 3 季、第 7 季等跨周顺延的规则需在建立周次模型时单独处理。

### 评分超过 10

**结论：** 题目说明，多支舞的评分可能取平均，奖励分可能均摊到评委／舞蹈分数，团队舞分数也会与个人成绩合并；因此大于 10 不能直接视为错误。[题目 PDF](../2026_MCM_Problem_C.pdf) 第 3 页。对原始 CSV 检查发现 221 个大于 10 的评分单元，涉及 83 条选手—周记录、29 个赛季—周组合，最大值为 13.3333。各单元的确切构成仍需逐周对照原始赛况，不能断定每个高分都由同一种奖励产生。

**可核实的例子：** 第 21 季第 8 周 Nick Carter 个人舞获得 30 分，并获得 3 分免疫奖励；题目数据将其记入评委字段，提供了超过 10 的具体解释。[赛季第 8 周记录](https://en.wikipedia.org/wiki/Dancing_with_the_Stars_%28American_TV_series%29_season_21)。

**涉及选手（按赛季、周次）：**

| 赛季 | 周次 | 至少一个评分超过 10 的选手 |
|---:|---:|---|
| 9 | 1 | Joanna Krupa, Aaron Carter, Mya, Donny Osmond, Kelly Osbourne |
| 9 | 6 | Mark Dacascos, Joanna Krupa, Aaron Carter, Mya, Donny Osmond |
| 10 | 6 | Chad Ochocinco, Pamela Anderson, Nicole Scherzinger, Erin Andrews |
| 11 | 6 | Kyle Massey, Brandy, Audrina Patridge |
| 12 | 9 | Chelsea Kane |
| 13 | 9 | Ricki Lake, Rob Kardashian |
| 14 | 6 | William Levy, Jaleel White, Donald Driver, Katherine Jenkins, Maria Menounos |
| 15 | 7 | Gilles Marini, Kelly Monaco, Apolo Anton Ohno, Emmitt Smith, Shawn Johnson, Melissa Rycroft |
| 16 | 7 | Alexandra Raisman |
| 17 | 6 | Brant Daugherty, Elizabeth Berkley Lauren, Amber Riley |
| 17 | 11 | Amber Riley |
| 19 | 8 | Janel Parrish, Alfonso Ribeiro, Bethany Mota |
| 20 | 7 | Willow Shields, Nastia Liukin, Noah Galloway |
| 21 | 8 | Nick Carter |
| 21 | 10 | Carlos PenaVega, Bindi Irwin |
| 23 | 8 | Laurie Hernandez, James Hinchcliffe |
| 24 | 7 | Simone Biles, Rashad Jennings, Normani |
| 26 | 3 | Adam Rippon |
| 28 | 8 | James Van Der Beek, Kel Mitchell, Hannah Brown |
| 30 | 7 | Olivia Jade |
| 30 | 8 | Melora Hardin, Suni Lee, JoJo Siwa, Amanda Kloots |
| 31 | 5 | Wayne Brady, Heidi D'Amelio, Charli D'Amelio, Gabby Windey |
| 31 | 8 | Trevor Donovan, Wayne Brady, Charli D'Amelio, Shangela |
| 32 | 6 | Xochitl Gomez, Ariana Madix |
| 32 | 8 | Ariana Madix |
| 32 | 9 | Xochitl Gomez, Jason Mraz |
| 33 | 6 | Chandler Kinney, Dwight Howard, Jenn Tran, Joey Graziadei |
| 34 | 7 | Robert Irwin, Alix Earle, Whitney Leavitt |
| 34 | 9 | Jordan Chiles, Robert Irwin, Whitney Leavitt, Dylan Efron |

**数据处理建议：** 保留原值与高分标记，不截断、不填补；建模时记录这是含奖金或合并舞蹈结果的题目口径，不能一律解释为评委单次原始打分。需要恢复单次舞蹈分数时，逐周查原始赛况；目前尚未逐条验证 221 个单元，任务保持待核查。

### 第 34 季第 1 周评委人数

**结论：** 2025 年 9 月 16 日首播只有 Derek Hough 与 Bruno Tonioli 两位评委。Carrie Ann Inaba 因病缺席，节目未安排替补，故数据中只有两个评委序号出现正分有现实依据，不应补出第三位评委分数。[TheWrap 当期报道](https://www.thewrap.com/dancing-with-the-stars-premiere-season-34-week-1-results-dwts/)；[TVLine](https://www.tvline.com/news/dancing-with-the-stars-carrie-ann-inaba-sick-season-34-premiere-1235514775/)。

**数据处理建议：** 保留两位评委的原始分数和缺失字段，标记当周为两位评委；跨周比较时考虑评委人数差异。首周没有淘汰，节目预告称前两周观众投票和评委分数会合并用于后续淘汰，因此不能将第 1 周和第 2 周视为完全独立的单周淘汰。[节目首播预告](https://www.detpress.com/storage/uploads/C6/66/C666039C-8947-B9A7-F1EC-C380A843610C/press-release-11-1444060.pdf)；[首播报道](https://www.thewrap.com/dancing-with-the-stars-premiere-season-34-week-1-results-dwts/)。
