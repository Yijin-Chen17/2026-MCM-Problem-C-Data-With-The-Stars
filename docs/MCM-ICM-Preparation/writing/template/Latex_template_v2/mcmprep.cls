% Thin article wrapper for this team's MCM/ICM writing practice.
% This file is custom configuration, not an official COMAP class.
\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{mcmprep}[2026/11/13 v2 Article-based MCM practice layout]
\LoadClass[12pt,letterpaper]{article}

% Explicitly retain the paper size implicit in the supplied article example.
\RequirePackage{geometry}
\geometry{letterpaper,left=1in,right=0.75in,top=1in,bottom=1in,headheight=15pt}

% Official text/math package order; keep article's default sizes and spacing.
\RequirePackage{newtxtext}
\RequirePackage{amsmath,amssymb,amsthm}
\RequirePackage{newtxmath}

\RequirePackage{iftex}
\ifPDFTeX
  \RequirePackage[pdftex]{graphicx}
\else
  \RequirePackage{graphicx}
\fi
\graphicspath{{./figures/}{./}}
\DeclareGraphicsExtensions{.pdf,.jpg,.png}
\RequirePackage{xcolor}
\RequirePackage{fancyhdr}
\RequirePackage{lastpage}
\fancyhf{}
% Header wording follows the previous team template; the font stays 12pt Times.
\fancyhead[L]{Team \#\ \Team}
\fancyhead[R]{Page \thepage\ of \pageref{LastPage}}

% Theorem numbering follows the supplied official article example.
\newtheorem{theorem}{Theorem}
\newtheorem{corollary}[theorem]{Corollary}
\newtheorem{lemma}[theorem]{Lemma}
\newtheorem{definition}{Definition}

% Extra capabilities do not replace the official article typography.
\RequirePackage{booktabs,array,tabularx,longtable,multirow}
\RequirePackage{caption}
\RequirePackage{subcaption}
\captionsetup{font=normalsize}
\captionsetup[subfigure]{font=normalsize}
\RequirePackage[toc,page,title,titletoc]{appendix}
\RequirePackage{listings}
\definecolor{codegreen}{rgb}{0,0.3,0}
\definecolor{codeblue}{rgb}{0,0,0.3}
\lstset{
  basicstyle=\ttfamily\normalsize,
  keywordstyle=\color{codeblue}\bfseries,
  commentstyle=\color{codegreen},
  stringstyle=\color{black},
  showstringspaces=false,
  showspaces=false,
  tabsize=4,
  frame=lines,
  breaklines=true,
  breakatwhitespace=false,
  breakautoindent=false,
  breakindent=1em,
  columns=fullflexible,
  keepspaces=true
}
\RequirePackage{xurl}
\RequirePackage{etoolbox}
\RequirePackage[hidelinks]{hyperref}
\setlength{\emergencystretch}{1em}

% Keep the standard article contents entries, but center the heading.
\renewcommand{\tableofcontents}{%
  \section*{\centering\contentsname}%
  \begingroup
  % Retain every entry and the 12pt font; tighten only section-entry gaps.
  \patchcmd{\l@section}{1.0em}{0.6em}{}{}%
  \@starttoc{toc}%
  \endgroup
}

\newcommand{\MakeSummaryTitle}{%
  \begin{center}
    {\Large\bfseries\PaperTitle\par}
    \medskip
    {\large\bfseries Summary\par}
  \end{center}%
}
\newcommand{\PrintSummaryKeywords}{%
  \par\medskip
  \noindent\textbf{Keywords: }\PaperKeywords\par
}

% Preserve the optional letter example without loading the old document class.
\newenvironment{letter}[1]
  {\par\noindent\textbf{#1}\par\medskip\noindent\ignorespaces}
  {\par}

% Same three-column summary header as the supplied official example.
\newcommand{\MakeSummaryHeader}{%
  \thispagestyle{empty}%
  \vspace*{-16ex}%
  \centerline{\begin{tabular}{*{3}{c}}
    \parbox[t]{0.3\linewidth}{\begin{center}
      \textbf{Problem Chosen}\\
      \Large\textcolor{red}{\Problem}
    \end{center}}
    & \parbox[t]{0.3\linewidth}{\begin{center}
      \textbf{\ContestYear\\MCM/ICM\\Summary Sheet}
    \end{center}}
    & \parbox[t]{0.3\linewidth}{\begin{center}
      \textbf{Team Control Number}\\
      \Large\textcolor{red}{\Team}
    \end{center}}\\
    \hline
  \end{tabular}}%
  \par\medskip
}
\endinput
