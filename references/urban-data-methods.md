# Urban Data and Methods: What Data, Models, and Indicators Can and Cannot Do

For questions about how tools and concepts—big data, urban models, smart cities, resilience—are used in urban research and planning, and where they mislead. Read when the user is doing urban
data analysis, building or reviewing an urban model, designing indicators, or writing or reviewing a smart city / resilience proposal. Modeling of scaling and form is in
`city-as-complex-system.md`; the economic mechanisms of land-use–transport models are in `land-use-transport.md`.

## Core arguments

1. **Big data cannot replace small data: big data are real-time and near-population-wide, but lack theory; planning still needs theory-driven data such as censuses and surveys.**
   The distinction drawn by Batty (2013a): big data are mostly generated automatically by sensors and transactions, real-time and near-population-wide, but lacking theory and biased toward the individual and the immediate;
   planning still needs theory-driven small data such as censuses and surveys, and the two are complementary. On this basis he argues that what matters for smart cities is not how big the data are, but open
   data and real-time availability. Kitchin (2013) adds the characteristics of big data—volume, velocity, variety, exhaustiveness, resolution, indexicality, relationality,
   flexibility—and the epistemological, methodological, and ethical challenges and risks it brings: geography needs to study big data critically, not only to do research with big data.
   Strength of evidence: mainstream methodological consensus; both are opinion pieces, not empirical.

2. **The "smart city" label mostly packages a high-tech version of the entrepreneurial city; technology solutions often bypass democratic processes and turn governance problems into technical problems.**
   Hollands (2008) points out that this label is vaguely defined and self-congratulatory, and that the smart cities so labeled are largely high-tech variants of the "entrepreneurial city."
   Shelton et al. (2015) examine how corporate proposals and urban politics shape each other to produce "actually existing smart cities":
   technology solutions often bypass democratic processes, replacing public participation with dashboard-style visualization. Townsend (2013) documents the risks of corporate dominance, boosterism, and
   the absence of citizens, and argues for an open, citizen-participatory "civic hacker" path. Contrast: Caragliu et al. (2011) give an operational definition—
   investing in human capital, social capital, transport, and ICT infrastructure and driving sustainable growth through participatory governance—and find that the creative class,
   urban environmental quality, education levels, and e-government use are positively correlated with urban economic performance, but cannot prove that smart city investment causes growth.
   Value judgment: who should lead the smart city is a value question; the literature offers warnings and a more inclusive definition.

3. **Operational urban models have a tradition starting with Lowry: simulating the city as a system for policy analysis, not foretelling the future.**
   Lowry (1964) is the first operational metropolitan land-use–transport model: three submodels—location of basic-sector employment, interaction of population and services, and road network
   assignment—iterated to equilibrium. Wegener (1994) reviewed twenty years after Lee's "Requiem for large-scale models": more than ten integrated
   land-use–transport models had actually been applied to policy analysis in metropolitan areas, and he proposed a framework for evaluating models on comprehensiveness, structure, theoretical basis, technique, dynamics,
   data, validation, operability, and application. Boundary: both are products of their time—Lowry is built on 1960s US household and employment
   structure, and Wegener's review stops at 1994; the newer generation of integrated models after that is not in this table. [Experience] When reviewing a model, ask item by item
   using Wegener's framework: validated to which base year? Are scenario differences larger than model error? Who uses it, and what policy question does it answer?

4. **Resilience is the capacity to maintain function after absorbing disturbance, not "standing still"; but urban resilience is a tension-ridden concept lacking measurement tools.**
   Holling (1973) distinguishes stability in ecosystems (small population fluctuations) from resilience (maintaining structure and function after absorbing disturbance), and argues that natural resource
   management should maintain resilience rather than pursue only a stable maximum yield—this distinction is the source of the concept's cross-disciplinary spread. Meerow et al. (2016)
   review definitions of urban resilience and propose a working definition: the capacity of an urban system and its social–ecological and social–technical networks to maintain or rapidly recover desired
   functions in the face of disturbance, to adapt to change, and to transform those systems that limit adaptive capacity; they also point to multiple tensions in the concept—resilience for whom, which equilibrium,
   what time scale. Implication: before saying a proposal "has resilience," answer "for whom, against what disturbance, by when," or it is empty talk.
   Strength of evidence: conceptual consensus, measurement unsettled.

5. **Indicators are not neutral: boundaries, scale, and purpose determine conclusions.** Arcaute et al. (2015) tested scaling laws with thousands of city boundary definitions,
   finding that exponents swing widely with the boundary definition and the correlation structure of the indicator. Handy & Niemeier (1997) point out that constructing accessibility measures must address the spatial
   distribution of opportunities, demand, travel impedance, and individual and place scales; there is no single correct measure, and the choice depends on the purpose of the evaluation. Scott (1998)
   argues from another direction: state simplifications made to render society "legible"—standard measures, cadastres, functional zoning—fail when combined with high modernism and
   when local practical knowledge is suppressed; Brasília is the urban planning case. Implication: ask three things of any urban indicator—how are boundaries drawn, at what scale, and for whose purpose.

6. **Correlation is not causation: self-selection and sorting are the most common traps in built-environment, neighborhood, and big data research.** In the meta-analysis by Ewing & Cervero (2010)
   most studies are cross-sectional correlations, self-selection is only partly addressed, and causal inference cannot be drawn directly. Combes et al. (2010), using French wage data,
   worker fixed effects, and historical and geological instruments, show that in estimating agglomeration effects the bias from reverse causality is relatively small, while sorting of high-skilled workers into high-productivity
   areas is the larger source of bias. Sampson et al. (2002) list selection bias as the most intractable methodological problem in neighborhood effects research, calling for experimental
   designs and systematic observation. Implication: before drawing causal conclusions from observational data, write down "who would choose to live here."

7. **New data sources widen the questions we can ask, but each carries sample and definition bias.** Mobile phone data: the mobility regularities reported by González et al. (2008)
   come from a single country and a limited time span. Administrative records: Chetty et al. (2014) use tax records of more than 40 million children and their parents
   to map the geography of intergenerational mobility in the United States, but the authors explicitly say it is descriptive and cannot identify causal mechanisms. Remote sensing plus socioeconomic data: Seto & Kaufmann
   (2003) estimate the socioeconomic drivers of urban land-use change in the Pearl River Delta with panel and random-coefficient models—a single region and specific period; the structure of drivers has changed since.
   Kitchin (2013) reminds us: big data often carry spatiotemporal references and are personal data; ethical risk is not an add-on. Implication:
   state whom the sample covers when reporting conclusions, and state conclusions only for the population the sample covers.

## How to use it when giving advice

**The user wants to do urban data analysis (mobile phone / POI / remote sensing / administrative data)**
- Write down who the sample is first: data source, time window, positioning or statistical definition; state conclusions only for the population the sample covers (González et al., 2008; Chetty et al., 2014).
- Declare boundaries and scale up front: how the city is delineated changes conclusions; run sensitivity checks in reporting (Arcaute et al., 2015).
- Metrics follow purpose: there is no single correct measure of accessibility (Handy & Niemeier, 1997).
- Correlation is not causation: write down the mechanisms of self-selection and sorting before deciding whether to attempt causal inference (Ewing & Cervero, 2010; Combes et al., 2010;
  Sampson et al., 2002).
- Pair big data with small data: use censuses and surveys to supply theory and representativeness (Batty, 2013a); write epistemological and ethical risks into the limitations (Kitchin, 2013).

**The user wants to build or review an urban model**
- Ask the purpose first: which policy question does it answer, who uses it—evaluation of operational models works backward from "application" (Wegener, 1994).
- Go item by item through the framework of Wegener (1994): comprehensiveness, structure, theoretical basis, technique, dynamics, data, validation, operability, and application.
- Validated to which base year? Are scenario differences larger than model error? [Experience]
- The coupling logic of land use and transport comes from the three submodels of Lowry (1964): basic sector, interaction of population and services, and road network assignment.
- Do not treat model output as prediction; the new generation of integrated models after 1994 is not in this table; verify separately when needed.

**The user wants to design indicators / make cross-city comparisons**
- Write the purpose sentence first: who reads the indicator, what it compares, and what decision it triggers (Handy & Niemeier, 1997).
- Boundary: administrative boundary / metropolitan area / contiguous built-up area—compare at least two definitions side by side (Arcaute et al., 2015).
- Scale: regularities at the neighborhood level do not transfer directly to the city, or vice versa [Experience].
- Beware the lure of "legibility": the tension between standardized measures and local knowledge (Scott, 1998).

**The user wants to write or review a smart city proposal**
- Ask three questions: who defined the problem (the firm or citizens)? What political processes does the technology replace? Is the data open? (Shelton et al., 2015;
  Hollands, 2008; Townsend, 2013).
- "Investing in smart cities brings growth" is a correlation, not a promise of returns (Caragliu et al., 2011).
- Measure with the standard of Batty (2013a): open data and real-time availability, not just the number of sensors.
- [Experience] When a proposal features "brain," "hub," or "one map," ask which discussion that should have been public it has replaced.

**The user wants to use the word "resilience"**
- State for whom, against what disturbance, and on what time scale (Meerow et al., 2016).
- Resilience is not stability: pursuing only a stable maximum yield sacrifices resilience (Holling, 1973).
- Resilience for whom may be a bad thing?—maintaining the status quo for some may lock in others [Experience] (Meerow et al., 2016).
- For climate-side resilience and adaptation, see `environment-climate-sustainability.md`.

## Common misconceptions

| Common claim | How the discipline sees it | Evidence |
|---|---|---|
| Enough data means no theory is needed | Big data lack theory and favor the immediate; planning still needs theory-driven small data | (Batty, 2013a; Kitchin, 2013) |
| Smart city = install sensors, put up big screens | Technology solutions often bypass democratic processes; dashboards replace participation | (Shelton et al., 2015; Hollands, 2008) |
| Smart city investment brings growth | Correlation; cannot prove causation | (Caragliu et al., 2011) |
| Model output is prediction | Operational models are for policy analysis; evaluate by validation and application | (Wegener, 1994; Lowry, 1964) |
| Resilience = stability, resisting change | Resilience is maintaining function after absorbing disturbance and includes adaptation and transformation | (Holling, 1973; Meerow et al., 2016) |
| One indicator can objectively describe a city | Boundaries, scale, and purpose determine measurement | (Arcaute et al., 2015; Handy & Niemeier, 1997) |
| The built environment correlates with travel, so it is the built environment's effect | Mostly cross-sectional correlations; self-selection is not adequately addressed | (Ewing & Cervero, 2010) |
| Mobile phone / administrative data are the full sample | Sample and definition bias; descriptive is not causal | (González et al., 2008; Chetty et al., 2014) |
| National standardized measures make cities easier to govern | Simplification fails when it suppresses local knowledge | (Scott, 1998) |

## Controversies and frontier

- **Opportunities and risks of big data** (mainstream but with tension): Batty (2013a) argues big and small data are complementary and that openness and real-time availability are key; Kitchin (2013)
  goes further, demanding that big data themselves become objects of critical research. Both were written in 2013 and do not address the AI-driven urban analysis that followed—that
  evidence is outside the table; when answering, mark "frontier, preliminary," and do not cite from memory.
- **Who leads the smart city** (value judgment): Townsend (2013) opposes the corporate-led top-down path to an open, citizen-participatory path;
  Shelton et al. (2015) show that actually existing smart cities are products of corporate proposals and urban politics shaping each other; Hollands (2008) offers only
  general principles for making smart cities more progressive and inclusive. Which way to go is a value question; the literature provides trade-offs.
- **Is urban resilience too elastic a concept** (conceptual controversy): the tensions listed by Meerow et al. (2016)—resilience for whom, which equilibrium—show that "resilience"
  can hold conflicting goals; take a stance before using it.
- **After the Lowry tradition**: models kept evolving after Wegener (1994); literature on integrated land-use–transport models and microsimulation is not in this table;
  mind the era when citing.
- **The cost of "legibility"** (contested): critics of Scott (1998) argue that his evidence selection is biased; the author is not opposed to the state as such.
- **Economic effects of smart cities** (preliminary): The correlations reported by Caragliu et al. (2011) are cross-sectional evidence from European cities; the causal direction is undetermined.

## Citation boundaries

- Batty (2013a): an opinion commentary written in 2013, does not address AI-driven urban analysis that followed. Most easily confused with the other book *The new science of cities*:
  cite Batty (2013a) for big data arguments; for complex systems arguments, cite Batty (2013b).
- Kitchin (2013): a short opinion piece.
- Hollands (2008): a critical polemic, not empirical. Shelton et al. (2015): a case analysis of specific corporate projects, cannot be used to dismiss all
  smart city practice; key points from general knowledge. Townsend (2013): a popular-audience book, with cases mostly around 2010; judgments about technology effects need updating.
- Caragliu et al. (2011): correlational analysis, European cities; cannot prove that smart city investment causes growth.
- Lowry (1964): a 1960s conceptual model, cited as the origin of the modeling tradition, not as a description of reality; key points from general knowledge. Wegener (1994):
  a 1994 state-of-the-art review.
- Holling (1973): an ecological theory paper; "resilience" has evolved in meaning after being borrowed by urban studies; key points from general knowledge. Meerow et al. (2016):
  a conceptual review, no measurement tool; key points from general knowledge.
- Arcaute et al. (2015): a single-country case. Handy & Niemeier (1997): a methodological article; the two cases are only illustrations; key points from general knowledge.
- Ewing & Cervero (2010): mostly cross-sectional correlations. Combes et al. (2010): French data, methodologically oriented. Sampson et al. (2002):
  a review mostly of the United States, with mechanism evidence mostly correlational.
- Chetty et al. (2014): descriptive analysis, US data. González et al. (2008): a single-country mobile phone sample. Seto & Kaufmann (2003):
  a single region, specific period.
- Scott (1998): argument from historical and comparative cases; the author is not opposed to the state as such.
