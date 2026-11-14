import { ArrowUpRight } from "lucide-react";
import { cn } from "@/utils/cn";
import HowItWorks from "./HowItWorks";
import { FlipReveal, SectionHeading } from "./ui/Motion";

const features = [
  {
    number: "01",
    title: "Understand your documents.",
    description: "Read judgments, petitions and contracts with their structure, context and source passages intact.",
    action: "See the workflow",
    href: "#how-it-works",
    dark: false,
  },
  {
    number: "02",
    title: "Keep research connected.",
    description: "Explore legal provisions and related cases, then follow the sources behind AI-assisted analysis.",
    action: "Explore evidence-first reading",
    href: "#intelligence",
    dark: false,
  },
  {
    number: "03",
    title: "Practise your reasoning.",
    description: "Build an argument, respond to opposing counsel and review your reasoning in an educational courtroom.",
    action: "Step into the case",
    href: "#courtroom",
    dark: true,
  },
];

export default function Capabilities() {
  return (
    <section id="features" className="scroll-mt-24 bg-ivory py-14 lg:py-16">
      <div className="container-x">
        <SectionHeading
          eyebrow="The workspace"
          title={<>One workspace. <span className="font-normal italic text-walnut">Every</span> layer of the law.</>}
          lede="From the first document to a clearer understanding, keep the work connected."
        />

        <div className="mt-8 grid gap-4 md:grid-cols-3 lg:gap-5">
          {features.map((feature, index) => (
            <FlipReveal key={feature.number} delay={index * 0.06}>
              <a
                href={feature.href}
                className={cn(
                  "group flex h-full flex-col rounded-[4px] border p-5 transition-colors duration-300 sm:p-6",
                  feature.dark
                    ? "border-navy bg-navy text-ivory hover:border-brass"
                    : "border-line bg-paper text-ink hover:border-brass"
                )}
              >
                <p className={cn("text-[11px] font-semibold tracking-[0.18em]", feature.dark ? "text-brass-light" : "text-brass")}>
                  {feature.number}
                </p>
                <h3 className="mt-3 font-serif text-[1.6rem] font-medium leading-tight">{feature.title}</h3>
                <p className={cn("mt-3 text-[14px] leading-relaxed", feature.dark ? "text-ivory/75" : "text-muted")}>
                  {feature.description}
                </p>
                <span className={cn("mt-5 flex items-center justify-between gap-3 text-[12px] font-semibold", feature.dark ? "text-brass-light" : "text-walnut")}>
                  {feature.action}
                  <ArrowUpRight className="h-4 w-4 shrink-0 transition-transform duration-300 motion-safe:group-hover:-translate-y-0.5 motion-safe:group-hover:translate-x-0.5" aria-hidden />
                </span>
              </a>
            </FlipReveal>
          ))}
        </div>

        <HowItWorks />
      </div>
    </section>
  );
}