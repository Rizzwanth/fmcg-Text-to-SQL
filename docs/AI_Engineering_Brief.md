AI Engineering
Assessment Brief
Consumer Goods (FMCG)  ·  Beverages Category  ·  Data & AI Team
Context
You are part of the Data & AI team at a Consumer Goods (FMCG) organisation, working on the Beverages category. Business users across functions frequently request:

• Promotional performance summaries
• Inventory movement insights
• Regional sales comparisons
• Product-level campaign impact

Currently, these requests are handled through manual dashboarding and ad-hoc analysis by data teams — leading to delayed decision-making, repetitive analysis, and heavy dependency on analysts.

Leadership wants to explore whether an AI-powered assistant can help business users obtain such insights conversationally — without needing to involve the data team for every request.

What We Provide

BriefThis document is the only thing we provide.Everything elseEnvironment setup, data sourcing, tooling, and infrastructure are entirely your responsibility.
You are expected to source or generate your own dataset, set up your own environment, choose your own tools, and build your solution end-to-end. This is intentional — how you handle the open-ended setup is part of the evaluation.

You Are Free to Use AI Tools
We actively encourage the use of AI tools throughout this assessment — for thinking, designing, coding, and prototyping. There is no penalty for using them. The evaluation is on your thinking, your decisions, and the quality of your output, not whether you wrote every line manually.

Suggested Free Tools

Supabase  Database & backendChatGPT / Gemini  Ideation & thinkingClaude / Claude Code  Ideation & codingGoogle AI Studio  API prototypingCursor / Windsurf  AI code editorsLangChain / LlamaIndex  LLM orchestrationReplit / Colab  Notebook & hostingThis list is not exhaustive — use whatever tools help you do your best work.
Suggested Dataset Structure
To help you get started, below is a guide to the kinds of data your AI assistant should be able to reason over. You do not need to use this exact structure — treat it as a reference for what realistic FMCG data looks like. All data can be synthetically generated.

1.  Sales & Promotions
This is the core dataset. It captures weekly sales performance alongside any active promotional activity. Most of the analytical questions the assistant should handle will be rooted here.

FieldTypeNotesweek_start_dateDateISO format. Weekly granularity, e.g. 2024-01-01, 2024-01-08.product_idString (FK)Foreign key linking to Product Master.store_idString (FK)Foreign key linking to Store Master.regionStringe.g. North, South, East, West. Can be denormalised here for convenience.units_soldIntegerTotal units sold in the week. Should vary meaningfully with promotion flag.revenueDecimalWeekly revenue in local currency. Derived from units × unit price × (1 ? discount).promotion_flagBooleanTrue if any promotion was active for this product/store in this week.promotion_typeStringe.g. Price Cut, BOGO, Display Feature, Bundle. Null when no promotion.discount_pctDecimal (0–1)Proportion of price discounted. Use 0 when no promotion is active.
2.  Inventory
Tracks stock movement at a weekly, store-product level. Enables questions about stockouts, over-stocking, and whether promotions led to inventory drawdown.

FieldTypeNotesweek_start_dateDateMust align to the same weekly grain as Sales & Promotions.product_idString (FK)Foreign key linking to Product Master.store_idString (FK)Foreign key linking to Store Master.opening_stockIntegerUnits on hand at the start of the week.units_receivedIntegerUnits restocked or delivered during the week.units_soldIntegerShould match units_sold in the Sales table for the same key.closing_stockIntegerCalculated: opening_stock + units_received ? units_sold.stockout_flagBooleanTrue if closing_stock reached zero at any point during the week.
3.  Product Master
A reference table for all beverages in the dataset. Allows the assistant to resolve product names, filter by category, and apply correct pricing.

FieldTypeNotesproduct_idString (PK)Unique identifier, e.g. BEV-001.product_nameStringHuman-readable name, e.g. Spark Lemon Sparkling Water 500ml.brandStringParent brand name.categoryStringe.g. Carbonated, Juice, Water, Energy, Dairy.sub_categoryStringe.g. Sparkling Water, Fruit Juice, Sports Drink.pack_size_mlIntegerVolume in millilitres, e.g. 250, 500, 1000.unit_priceDecimalStandard retail price before any discount.
4.  Store Master
A reference table for retail locations. Enables regional filtering, store-type breakdowns, and geographic comparisons.

FieldTypeNotesstore_idString (PK)Unique identifier, e.g. STR-042.store_nameStringe.g. FreshMart Central, QuickStop Southside.regionStringHigh-level grouping: North, South, East, West.cityStringCity or town name.store_formatStringe.g. Supermarket, Hypermarket, Convenience, Wholesale.
Tip for simulation: Aim for at least 4 regions, 10–20 products across 3–5 categories, 20–50 stores, and 12–24 weeks of history. Make promotions visible in the data — units sold should be noticeably higher in promotion weeks to give the AI something meaningful to detect


M4Thinking — System Design & Discovery
Purpose: Evaluates how the candidate approached the assigned problem.
User Input Required
Key design decisionsDescribe the key design decisions made during your discovery phase.Pivots & approach changesDocument any major approach changes or pivots you encountered.Artifact Upload (1)Initial Design Brief / ScratchpadArtifact Upload (2)Thinking Transcript. Your chats with Chatgpt or Gemini or claude. The chats you used to think about the problem definition
M5Data Pipeline
Purpose: Evaluates the candidate’s strategy regarding data sourcing, structures, and cleansing.
User Input Required
Core datasetsDescribe the core datasets used in your solution.Dataset rationaleExplain why this dataset structure makes sense for the problem.Generation methodDropdown: Manual  |  Synthetic  |  Hybrid  |  FoundChallengesDescribe major challenges faced in data creation or validation.Artifact Upload (1)Dataset sample fileArtifact Upload (2)Generation scripts / notebooks with chats with CHATGPT, Gemini, Claude to generate synthetic data
M6Build & Code
Purpose: Gathers the actual source code and evaluates debugging capabilities.
User Input Required
GitHub Repository LinkLink to the repository containing your assessment solution.Biggest technical issueDescribe the biggest technical issue you faced during the build.Resolution documentationProvide step-by-step documentation of how you solved it.Artifact UploadChats with vibe coding tool or inputs to vibe coding tools to build the prototype
M7System & Deployment
Purpose: Evaluates modern infrastructure capabilities and deployment success.
User Input Required
Deployment typeDropdown: Local Only  |  Cloud  |  HybridDeployed Backend API URLProvide the deployed backend API URL (if applicable).Deployed UI / App URLProvide the deployed UI or app URL (if applicable).
M8Communication
Purpose: Evaluates soft skills, documentation, and the ability to pitch an architectural decision.
User Input Required
Presentation structureExplain how you structured your presentation.Artifact UploadDirect upload of the Slide Deck (PPTX or PDF)
M9Reflection
Purpose: Assesses the candidate’s self-awareness and learning velocity.
User Input Required
Version 2.0 improvementsList 3 things you would improve in a second version of your solution.Core learningsDescribe your core technical or operational learnings from this assessment.System failure pointsProvide a transparent evaluation of where your current system theoretically breaks or fails.

Evaluation Criteria

DimensionWhat We Look ForProblem FramingClear decomposition of the problem; understanding of scope and constraints. How well you use prompt engineering, bias detection, reflection to engage with AI toolsSolution DesignJustified architecture choices; appropriate use of agentic patterns and LLM capabilitiesData ReasoningThoughtful query generation strategy; correct mapping of intent to data outputRisk AwarenessIdentification of hallucination, edge cases, and failure modes with credible mitigationsImplementationWorking prototype with clean logic; AI tools used effectivelyCommunicationAbility to explain trade-offs, defend decisions, and discuss limitations clearly
Good luck. We look forward to seeing your thinking in action.
AI Engineering Assessment
