FROM coredns/coredns:1.14.4
COPY --chmod=0444 Corefile /Corefile
USER 65532:65532
ENTRYPOINT ["/coredns"]
CMD ["-conf", "/Corefile"]
