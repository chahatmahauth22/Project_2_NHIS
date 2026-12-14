"""core/formulas.py - the formula sheet: (category, topic, formula, worked example)."""
from __future__ import annotations

from typing import List, Tuple

F = [
 # ---------------------------------------------------------------- Algebra
 ("Algebra", "Quadratic roots", "x = (−b ± √(b² − 4ac)) / 2a", "x² − 5x + 6 = 0 → x = (5 ± 1)/2 = 3, 2"),
 ("Algebra", "Sum & product of roots", "α + β = −b/a ,  αβ = c/a", "2x² − 6x + 4 = 0 → sum 3, product 2"),
 ("Algebra", "Discriminant", "D = b² − 4ac  (D>0 real distinct, D=0 equal, D<0 complex)", "x² + x + 1: D = −3 → complex roots"),
 ("Algebra", "(a+b)², (a−b)²", "a² ± 2ab + b²", "(x+3)² = x² + 6x + 9"),
 ("Algebra", "a² − b²", "(a − b)(a + b)", "99² − 1 = 98 × 100 = 9800"),
 ("Algebra", "a³ ± b³", "(a ± b)(a² ∓ ab + b²)", "8 + 27 = (2+3)(4 − 6 + 9) = 35"),
 ("Algebra", "(a+b)³", "a³ + 3a²b + 3ab² + b³", "(x+1)³ = x³ + 3x² + 3x + 1"),
 ("Algebra", "Binomial theorem", "(x+y)ⁿ = Σ nCr xⁿ⁻ʳ yʳ ;  general term T(r+1) = nCr xⁿ⁻ʳ yʳ", "Coefficient of x² in (1+x)⁵ = 5C2 = 10"),
 ("Algebra", "Logarithm rules", "log(ab) = log a + log b ; log(a/b) = log a − log b ; log aⁿ = n log a", "log 8 = 3 log 2"),
 ("Algebra", "Change of base", "logₐ b = log b / log a  = 1 / log_b a", "log₂ 8 = ln 8 / ln 2 = 3"),
 ("Algebra", "Exponent rules", "aᵐ·aⁿ = aᵐ⁺ⁿ ; (aᵐ)ⁿ = aᵐⁿ ; a⁰ = 1 ; a⁻ⁿ = 1/aⁿ", "2³ · 2⁴ = 2⁷ = 128"),
 ("Algebra", "Modulus", "|x| < a ⇔ −a < x < a ;  |x| > a ⇔ x < −a or x > a", "|x − 2| < 3 → −1 < x < 5"),
 ("Algebra", "Complex numbers", "i² = −1 ; |a+bi| = √(a²+b²) ; conjugate = a − bi ; z·z̄ = |z|²", "|3+4i| = 5"),
 ("Algebra", "Cube roots of unity", "1 + ω + ω² = 0 ,  ω³ = 1", "ω² + ω + 1 = 0"),
 ("Algebra", "De Moivre", "(cosθ + i sinθ)ⁿ = cos nθ + i sin nθ", "(cos 30° + i sin 30°)² = cos 60° + i sin 60°"),
 # ---------------------------------------------------------------- Sequences
 ("Sequences & Series", "AP nth term", "aₙ = a + (n−1)d", "2, 5, 8 … a₁₀ = 2 + 9·3 = 29"),
 ("Sequences & Series", "AP sum", "Sₙ = n/2 [2a + (n−1)d] = n/2 (a + l)", "1+2+…+100 = 100/2 (1+100) = 5050"),
 ("Sequences & Series", "GP nth term", "aₙ = a rⁿ⁻¹", "3, 6, 12 … a₅ = 3·2⁴ = 48"),
 ("Sequences & Series", "GP sum", "Sₙ = a(rⁿ − 1)/(r − 1) ;  S∞ = a/(1 − r) for |r|<1", "1 + ½ + ¼ + … = 2"),
 ("Sequences & Series", "Means", "AM = (a+b)/2 ; GM = √(ab) ; HM = 2ab/(a+b) ; AM ≥ GM ≥ HM", "a=4, b=9: AM 6.5, GM 6, HM 5.54"),
 ("Sequences & Series", "Σn, Σn², Σn³", "n(n+1)/2 ;  n(n+1)(2n+1)/6 ;  [n(n+1)/2]²", "1²+2²+3²+4² = 4·5·9/6 = 30"),
 ("Sequences & Series", "Harmonic progression", "If a, b, c are in HP then 1/a, 1/b, 1/c are in AP", "HP: 1, 1/2, 1/3 ↔ AP: 1, 2, 3"),
 # ---------------------------------------------------------------- Trigonometry
 ("Trigonometry", "Pythagorean identities", "sin²θ + cos²θ = 1 ; 1 + tan²θ = sec²θ ; 1 + cot²θ = cosec²θ", "sinθ = 3/5 → cosθ = 4/5"),
 ("Trigonometry", "Sum / difference", "sin(A±B) = sinA cosB ± cosA sinB ; cos(A±B) = cosA cosB ∓ sinA sinB", "sin 75° = sin(45°+30°) = (√6+√2)/4"),
 ("Trigonometry", "tan(A±B)", "(tanA ± tanB) / (1 ∓ tanA tanB)", "tan 75° = (1+tan30°)/(1−tan30°) = 2+√3"),
 ("Trigonometry", "Double angle", "sin2A = 2 sinA cosA ; cos2A = cos²A − sin²A = 2cos²A − 1 = 1 − 2sin²A ; tan2A = 2tanA/(1−tan²A)", "cos 60° = 2cos²30° − 1 = ½"),
 ("Trigonometry", "Triple angle", "sin3A = 3sinA − 4sin³A ; cos3A = 4cos³A − 3cosA", "sin 90° = 3(½) − 4(⅛) = 1"),
 ("Trigonometry", "Half angle", "sin²(A/2) = (1−cosA)/2 ; cos²(A/2) = (1+cosA)/2", "sin² 15° = (1 − cos30°)/2"),
 ("Trigonometry", "Product to sum", "2 sinA cosB = sin(A+B) + sin(A−B) ; 2 cosA cosB = cos(A+B) + cos(A−B)", "2 sin75° cos15° = sin90° + sin60°"),
 ("Trigonometry", "Sum to product", "sinC + sinD = 2 sin((C+D)/2) cos((C−D)/2)", "sin50° + sin10° = 2 sin30° cos20°"),
 ("Trigonometry", "Values", "sin: 0°,30°,45°,60°,90° = 0, ½, 1/√2, √3/2, 1   (cos is the reverse)", "tan45° = 1, tan60° = √3"),
 ("Trigonometry", "Sine rule", "a/sinA = b/sinB = c/sinC = 2R", "a=10, A=30°, → 2R = 20"),
 ("Trigonometry", "Cosine rule", "a² = b² + c² − 2bc cosA", "b=3, c=4, A=90° → a = 5"),
 ("Trigonometry", "Area of triangle", "½ bc sinA = √(s(s−a)(s−b)(s−c))  with s = (a+b+c)/2", "3-4-5 triangle: s=6 → area = 6"),
 ("Trigonometry", "General solutions", "sinθ = sinα → θ = nπ + (−1)ⁿα ; cosθ = cosα → θ = 2nπ ± α ; tanθ = tanα → θ = nπ + α", "sinθ = ½ → θ = nπ + (−1)ⁿ π/6"),
 ("Trigonometry", "Inverse trig", "sin⁻¹x + cos⁻¹x = π/2 ; tan⁻¹x + cot⁻¹x = π/2 ; tan⁻¹x + tan⁻¹y = tan⁻¹((x+y)/(1−xy))", "tan⁻¹1 + tan⁻¹2 + tan⁻¹3 = π"),
 ("Trigonometry", "Degrees ↔ radians", "180° = π rad ;  rad = deg × π/180", "60° = π/3"),
 ("Trigonometry", "Heights & distances", "tanθ = height / base ; height = d tanθ", "Angle 30°, d = 30 m → h = 17.3 m"),
 # ---------------------------------------------------------------- Coordinate geometry
 ("Coordinate Geometry", "Distance", "d = √((x₂−x₁)² + (y₂−y₁)²)", "(1,2),(4,6) → 5"),
 ("Coordinate Geometry", "Section formula", "internal: ((m x₂ + n x₁)/(m+n), (m y₂ + n y₁)/(m+n)) ; midpoint = average", "Divide (0,0),(6,3) in 1:2 → (2,1)"),
 ("Coordinate Geometry", "Area of triangle", "½ |x₁(y₂−y₃) + x₂(y₃−y₁) + x₃(y₁−y₂)|", "(0,0),(4,0),(0,3) → 6"),
 ("Coordinate Geometry", "Centroid / Incentre", "G = ((x₁+x₂+x₃)/3, (y₁+y₂+y₃)/3) ; I = ((ax₁+bx₂+cx₃)/(a+b+c), …)", "(0,0),(3,0),(0,3) → G = (1,1)"),
 ("Coordinate Geometry", "Slope", "m = (y₂−y₁)/(x₂−x₁) = tanθ ; parallel m₁=m₂ ; perpendicular m₁m₂ = −1", "(1,2),(3,6) → m = 2"),
 ("Coordinate Geometry", "Line equations", "y = mx + c ; y−y₁ = m(x−x₁) ; x/a + y/b = 1", "slope 2 through (1,3): y = 2x + 1"),
 ("Coordinate Geometry", "Angle between lines", "tanθ = |(m₁ − m₂)/(1 + m₁m₂)|", "m₁=1, m₂=0 → θ = 45°"),
 ("Coordinate Geometry", "Distance point → line", "d = |Ax₁ + By₁ + C| / √(A² + B²)", "(0,0) to 3x+4y−10=0 → 2"),
 ("Coordinate Geometry", "Parallel lines distance", "d = |C₁ − C₂| / √(A² + B²)", "x+y=1 and x+y=3 → 2/√2 = √2"),
 ("Coordinate Geometry", "Circle", "(x−h)² + (y−k)² = r² ; general x²+y²+2gx+2fy+c=0 → centre (−g,−f), r = √(g²+f²−c)", "x²+y²−4x+6y−12=0 → centre (2,−3), r=5"),
 ("Coordinate Geometry", "Parabola y² = 4ax", "focus (a,0) ; directrix x = −a ; latus rectum 4a ; vertex (0,0)", "y² = 8x → a = 2, focus (2,0)"),
 ("Coordinate Geometry", "Ellipse x²/a² + y²/b² = 1", "e = √(1 − b²/a²) ; foci (±ae, 0) ; latus rectum 2b²/a", "x²/25 + y²/9 = 1 → e = 4/5"),
 ("Coordinate Geometry", "Hyperbola x²/a² − y²/b² = 1", "e = √(1 + b²/a²) ; foci (±ae, 0) ; asymptotes y = ±(b/a)x", "x²/9 − y²/16 = 1 → e = 5/3"),
 ("Coordinate Geometry", "3-D distance", "d = √((x₂−x₁)² + (y₂−y₁)² + (z₂−z₁)²)", "(0,0,0),(1,2,2) → 3"),
 # ---------------------------------------------------------------- Calculus
 ("Calculus", "Limits", "lim sinx/x = 1 ; lim (1+x)^(1/x) = e ; lim (eˣ−1)/x = 1 ; lim (aˣ−1)/x = ln a ; lim ln(1+x)/x = 1", "lim (sin 3x)/x = 3"),
 ("Calculus", "Basic derivatives", "(xⁿ)′ = nxⁿ⁻¹ ; (eˣ)′ = eˣ ; (ln x)′ = 1/x ; (aˣ)′ = aˣ ln a", "d/dx x⁵ = 5x⁴"),
 ("Calculus", "Trig derivatives", "(sin x)′ = cos x ; (cos x)′ = −sin x ; (tan x)′ = sec²x ; (sec x)′ = sec x tan x", "d/dx tan x = sec²x"),
 ("Calculus", "Inverse trig derivatives", "(sin⁻¹x)′ = 1/√(1−x²) ; (tan⁻¹x)′ = 1/(1+x²) ; (sec⁻¹x)′ = 1/(|x|√(x²−1))", "d/dx tan⁻¹x at 1 = ½"),
 ("Calculus", "Product, quotient, chain", "(uv)′ = u′v + uv′ ; (u/v)′ = (u′v − uv′)/v² ; (f(g))′ = f′(g)·g′", "d/dx x²eˣ = 2xeˣ + x²eˣ"),
 ("Calculus", "Maxima / minima", "f′(x) = 0 ; f″ < 0 → maximum ; f″ > 0 → minimum", "f = x² − 4x → x = 2 is a minimum"),
 ("Calculus", "L'Hôpital", "If limit is 0/0 or ∞/∞ : lim f/g = lim f′/g′", "lim (x² − 1)/(x − 1) = lim 2x = 2"),
 ("Calculus", "Basic integrals", "∫xⁿ dx = xⁿ⁺¹/(n+1) (n≠−1) ; ∫1/x dx = ln|x| ; ∫eˣ dx = eˣ ; ∫aˣ dx = aˣ/ln a", "∫x³ dx = x⁴/4 + C"),
 ("Calculus", "Trig integrals", "∫sin x = −cos x ; ∫cos x = sin x ; ∫sec²x = tan x ; ∫tan x = ln|sec x|", "∫cos x dx = sin x + C"),
 ("Calculus", "Standard integrals", "∫dx/(x²+a²) = (1/a)tan⁻¹(x/a) ; ∫dx/√(a²−x²) = sin⁻¹(x/a) ; ∫dx/(x²−a²) = (1/2a)ln|(x−a)/(x+a)|", "∫dx/(x²+4) = ½ tan⁻¹(x/2)"),
 ("Calculus", "Integration by parts", "∫u v dx = u∫v dx − ∫(u′ ∫v dx) dx    (ILATE order)", "∫x eˣ dx = x eˣ − eˣ + C"),
 ("Calculus", "Definite integral properties", "∫ₐᵇ f(x)dx = ∫ₐᵇ f(a+b−x)dx ; ∫₀ᵃ f(x)dx = ∫₀ᵃ f(a−x)dx ; even f: 2∫₀ᵃ ; odd f: 0 over (−a,a)", "∫₋₁¹ x³ dx = 0"),
 ("Calculus", "Area under curve", "A = ∫ₐᵇ |f(x)| dx ;  between curves ∫(upper − lower) dx", "Area under y=x² from 0 to 3 = 9"),
 ("Calculus", "Differential equation", "dy/dx + Py = Q → IF = e^∫P dx ; y·IF = ∫Q·IF dx", "dy/dx + y = 1 → y = 1 + Ce⁻ˣ"),
 # ---------------------------------------------------------------- Probability
 ("Probability & Counting", "Permutation", "nPr = n!/(n−r)!", "5P2 = 20"),
 ("Probability & Counting", "Combination", "nCr = n!/(r!(n−r)!) ; nCr = nC(n−r)", "10C3 = 120"),
 ("Probability & Counting", "Arrangements with repeats", "n!/(p! q! r!) ;  circular: (n−1)!", "MISSISSIPPI: 11!/(4!4!2!) = 34650"),
 ("Probability & Counting", "Probability", "P(E) = favourable / total ; P(E′) = 1 − P(E)", "Die: P(even) = 3/6 = ½"),
 ("Probability & Counting", "Addition rule", "P(A∪B) = P(A) + P(B) − P(A∩B)", "P(A)=.5, P(B)=.4, P(A∩B)=.2 → .7"),
 ("Probability & Counting", "Conditional", "P(A|B) = P(A∩B)/P(B) ; independent: P(A∩B) = P(A)P(B)", "P(A∩B)=.2, P(B)=.4 → .5"),
 ("Probability & Counting", "Bayes' theorem", "P(Aᵢ|B) = P(B|Aᵢ)P(Aᵢ) / Σ P(B|Aⱼ)P(Aⱼ)", "Used for 'which bag was it from' problems"),
 ("Probability & Counting", "Binomial distribution", "P(X=k) = nCk pᵏ qⁿ⁻ᵏ ; mean = np ; var = npq", "n=4,p=½,k=2 → 6/16"),
 ("Probability & Counting", "Poisson", "P(X=k) = e⁻λ λᵏ / k! ; mean = var = λ", "λ=2, k=0 → e⁻² = 0.135"),
 ("Probability & Counting", "Inclusion-exclusion", "n(A∪B) = n(A) + n(B) − n(A∩B) ; n(A∪B∪C) = ΣA − ΣAB + ABC", "n(A)=30,n(B)=25,n(A∩B)=10 → 45"),
 ("Probability & Counting", "Dearrangements", "Dₙ = n! (1 − 1/1! + 1/2! − … + (−1)ⁿ/n!)", "D₃ = 2, D₄ = 9"),
 # ---------------------------------------------------------------- Statistics
 ("Statistics", "Mean", "x̄ = Σx/n ; weighted = Σwx/Σw ; grouped (step) = A + h·Σfu/Σf", "2,4,6 → 4"),
 ("Statistics", "Median / Mode", "Median (grouped) = L + ((n/2 − cf)/f)·h ; Mode = L + (f₁−f₀)/(2f₁−f₀−f₂)·h ; Mode = 3 Median − 2 Mean", "Mean 10, median 9 → mode ≈ 7"),
 ("Statistics", "Variance & SD", "σ² = Σ(x−x̄)²/n = Σx²/n − x̄² ; sample s² = Σ(x−x̄)²/(n−1)", "2,4,4,4,5,5,7,9 → σ = 2"),
 ("Statistics", "Coefficient of variation", "CV = (σ / x̄) × 100 %", "σ=2, mean=5 → 40 %"),
 ("Statistics", "Correlation", "r = Σ(x−x̄)(y−ȳ) / √(Σ(x−x̄)² Σ(y−ȳ)²) ; −1 ≤ r ≤ 1", "Perfect line → r = ±1"),
 ("Statistics", "Regression", "y − ȳ = b_yx (x − x̄) ; b_yx = r σy/σx ; b_xy = r σx/σy ; r² = b_yx b_xy", "b_yx=0.8, b_xy=0.5 → r = 0.632"),
 ("Statistics", "Normal distribution", "z = (x − μ)/σ ; 68-95-99.7 rule", "x=60, μ=50, σ=10 → z = 1"),
 # ---------------------------------------------------------------- Matrices
 ("Matrices & Determinants", "2×2 determinant & inverse", "|a b; c d| = ad − bc ; A⁻¹ = 1/(ad−bc) · [d −b; −c a]", "[2 1; 1 3] → det 5, inverse [3/5 −1/5; −1/5 2/5]"),
 ("Matrices & Determinants", "Properties", "|AB| = |A||B| ; |Aᵀ| = |A| ; |kA| = kⁿ|A| ; (AB)ᵀ = BᵀAᵀ ; (AB)⁻¹ = B⁻¹A⁻¹", "3×3: |2A| = 8|A|"),
 ("Matrices & Determinants", "Adjoint & inverse", "A·adj(A) = |A|·I ; A⁻¹ = adj(A)/|A| ; |adj A| = |A|ⁿ⁻¹", "n=3 → |adj A| = |A|²"),
 ("Matrices & Determinants", "Cramer's rule", "x = Dₓ/D , y = D_y/D  (D ≠ 0)", "x+y=5, x−y=1 → D=−2, Dx=−6 → x = 3"),
 ("Matrices & Determinants", "Cayley-Hamilton", "Every square matrix satisfies its own characteristic equation |A − λI| = 0", "Use it to find A⁻¹ or A⁴"),
 ("Matrices & Determinants", "Types", "Symmetric Aᵀ = A ; skew-symmetric Aᵀ = −A ; orthogonal AAᵀ = I ; idempotent A² = A", "Diagonal of skew-symmetric = 0"),
 # ---------------------------------------------------------------- Mensuration
 ("Mensuration", "Circle", "Area πr² ; circumference 2πr ; sector area ½r²θ ; arc rθ (θ in rad)", "r = 7 → area 154"),
 ("Mensuration", "Triangle", "½ b h ; equilateral (√3/4)a² ; inradius r = Area/s ; circumradius R = abc/(4·Area)", "side 4 → 6.93"),
 ("Mensuration", "Quadrilaterals", "Rectangle lb ; parallelogram bh ; rhombus ½d₁d₂ ; trapezium ½(a+b)h", "d₁=6, d₂=8 → 24"),
 ("Mensuration", "Cube", "Volume a³ ; surface 6a² ; diagonal a√3", "a=3 → V 27, diagonal 5.20"),
 ("Mensuration", "Cuboid", "Volume lbh ; surface 2(lb+bh+hl) ; diagonal √(l²+b²+h²)", "3×4×12 → diagonal 13"),
 ("Mensuration", "Cylinder", "Volume πr²h ; curved 2πrh ; total 2πr(r+h)", "r=7,h=10 → V 1540"),
 ("Mensuration", "Cone", "Volume ⅓πr²h ; slant l = √(r²+h²) ; curved πrl ; total πr(r+l)", "r=3,h=4 → l = 5, curved 15π"),
 ("Mensuration", "Sphere", "Volume 4/3 πr³ ; surface 4πr² ; hemisphere 2/3 πr³ , curved 2πr², total 3πr²", "r=3 → V 36π"),
 # ---------------------------------------------------------------- Sets & relations
 ("Sets, Relations & Logic", "Number of subsets", "2ⁿ ; proper subsets 2ⁿ − 1 ; power set has 2ⁿ elements", "n=3 → 8 subsets"),
 ("Sets, Relations & Logic", "Relations & functions", "Relations on n-element set: 2^(n²) ; functions A→B: |B|^|A| ; one-one: nPm ; bijections n!", "|A|=3,|B|=2 → 8 functions"),
 ("Sets, Relations & Logic", "De Morgan", "(A∪B)′ = A′∩B′ ;  (A∩B)′ = A′∪B′ ;  ¬(p∧q) ≡ ¬p∨¬q", "Same laws in Boolean algebra"),
 ("Sets, Relations & Logic", "Logic equivalences", "p→q ≡ ¬p∨q ; contrapositive ¬q→¬p ; p↔q ≡ (p→q)∧(q→p)", "p→q is false only when p=T, q=F"),
 ("Sets, Relations & Logic", "Equivalence relation", "Reflexive + symmetric + transitive", "'is parallel to' on lines"),
 # ---------------------------------------------------------------- Vectors
 ("Vectors & 3D", "Dot product", "a·b = |a||b|cosθ = a₁b₁ + a₂b₂ + a₃b₃", "(1,2,3)·(4,5,6) = 32"),
 ("Vectors & 3D", "Cross product", "|a×b| = |a||b|sinθ ; a×b = det[i j k; a₁ a₂ a₃; b₁ b₂ b₃]", "i × j = k"),
 ("Vectors & 3D", "Scalar triple product", "[a b c] = a·(b×c) = volume of parallelepiped", "Coplanar if [a b c] = 0"),
 ("Vectors & 3D", "Projection", "Projection of a on b = (a·b)/|b|", "a=(3,4), b=(1,0) → 3"),
 ("Vectors & 3D", "Plane & line in 3D", "Plane: ax+by+cz+d=0 ; distance = |ax₁+by₁+cz₁+d|/√(a²+b²+c²)", "x+2y+2z=9 from origin → 3"),
 # ---------------------------------------------------------------- Arithmetic & aptitude
 ("Arithmetic & Aptitude", "Percentage change", "(new − old)/old × 100", "80 → 100 = +25 %"),
 ("Arithmetic & Aptitude", "Profit & loss", "Profit % = (SP−CP)/CP × 100 ; SP = CP(1 ± %/100)", "CP 200, SP 250 → 25 %"),
 ("Arithmetic & Aptitude", "Successive discounts", "Net = a + b − ab/100 %", "20 % then 10 % → 28 %"),
 ("Arithmetic & Aptitude", "Simple interest", "SI = PRT/100", "P 5000, 8 %, 3 y → 1200"),
 ("Arithmetic & Aptitude", "Compound interest", "A = P(1 + R/100)ᵗ ; CI = A − P", "P 10000, 10 %, 2 y → 2100"),
 ("Arithmetic & Aptitude", "Speed, distance, time", "d = s t ; average speed (equal distances) = 2ab/(a+b) ; 1 km/h = 5/18 m/s", "40 & 60 km/h → 48 km/h"),
 ("Arithmetic & Aptitude", "Relative speed", "Same direction: a − b ; opposite: a + b ; train crossing pole: length/speed", "60 & 40 km/h opposite → 100"),
 ("Arithmetic & Aptitude", "Boats & streams", "Downstream = u + v ; upstream = u − v ; still water u = (d + up)/2", "10 & 4 → down 14, up 6"),
 ("Arithmetic & Aptitude", "Work & time", "Together: 1/a + 1/b = 1/T ; T = ab/(a+b)", "6 & 12 days → 4 days"),
 ("Arithmetic & Aptitude", "Mixtures", "Rule of alligation: (cheaper qty)/(dearer qty) = (d − m)/(m − c)", "₹20 & ₹30 mixed for ₹26 → 4:6"),
 ("Arithmetic & Aptitude", "Ratio & proportion", "a:b = c:d ⇔ ad = bc ; if a/b = c/d then (a+b)/(a−b) = (c+d)/(c−d)", "3:4 = 9:12"),
 ("Arithmetic & Aptitude", "LCM & HCF", "LCM × HCF = product of two numbers", "12 & 18: HCF 6, LCM 36"),
 ("Arithmetic & Aptitude", "Divisibility", "3: digit sum ; 9: digit sum ; 11: alternate sum ; 4: last two digits ; 8: last three", "3465 → 3−4+6−5 = 0 → divisible by 11"),
 ("Arithmetic & Aptitude", "Remainders", "Fermat: a^(p−1) ≡ 1 (mod p) ; Wilson: (p−1)! ≡ −1 (mod p) ; number of divisors of p^a q^b = (a+1)(b+1)", "12 = 2²·3 → 6 divisors"),
 ("Arithmetic & Aptitude", "Clocks & calendars", "Angle = |30H − 5.5M| ; 1 ordinary year = 1 odd day, leap = 2", "3:00 → 90°"),
 ("Arithmetic & Aptitude", "Averages", "Average = sum/count ; new average after adding x = (old sum + x)/(n+1)", "Avg of 5 is 20, add 32 → 22"),
 # ---------------------------------------------------------------- Computer awareness
 ("Computer Awareness", "Number systems", "Binary ↔ octal: groups of 3 bits ; binary ↔ hex: groups of 4 bits ; 2ⁿ values in n bits", "1011 0110 = B6 hex = 266 octal"),
 ("Computer Awareness", "Two's complement", "−x = (invert bits of x) + 1 ; n-bit range −2ⁿ⁻¹ … 2ⁿ⁻¹ − 1", "8-bit −5 = 11111011"),
 ("Computer Awareness", "Storage units", "1 byte = 8 bits ; 1 KB = 1024 B ; 1 MB = 1024 KB ; 1 GB = 1024 MB", "2 GB = 2,097,152 KB"),
 ("Computer Awareness", "Boolean laws", "A + A′ = 1 ; A·A′ = 0 ; A + AB = A ; A + A′B = A + B ; De Morgan", "A + A′B = A + B"),
 ("Computer Awareness", "Universal gates", "NAND and NOR can build every other gate", "NOT A = A NAND A"),
 ("Computer Awareness", "Half / full adder", "Half: Sum = A⊕B, Carry = A·B ; Full: Sum = A⊕B⊕Cin, Cout = AB + Cin(A⊕B)", "1 + 1 → sum 0, carry 1"),
 ("Computer Awareness", "Time complexity", "O(1) < O(log n) < O(n) < O(n log n) < O(n²) < O(2ⁿ) < O(n!) ; binary search O(log n)", "Bubble sort O(n²)"),
 ("Computer Awareness", "Data structure facts", "Stack = LIFO ; queue = FIFO ; binary tree with n nodes has n−1 edges ; complete graph edges = n(n−1)/2", "K₅ has 10 edges"),
 ("Computer Awareness", "Tree counts", "Max nodes at level l = 2ˡ ; max nodes in height h = 2ʰ⁺¹ − 1", "h = 3 → 15 nodes"),
 ("Computer Awareness", "Networking", "IPv4 = 32 bits ; IPv6 = 128 bits ; subnet hosts = 2^(host bits) − 2", "/24 → 254 hosts"),
]

CATEGORIES: List[str] = []
for _c, *_ in F:
    if _c not in CATEGORIES:
        CATEGORIES.append(_c)


def search(query: str, category: str = "All") -> List[Tuple[str, str, str, str]]:
    q = (query or "").lower().strip()
    out = []
    for row in F:
        if category not in ("All", row[0]):
            continue
        if not q or any(q in part.lower() for part in row):
            out.append(row)
    return out
