# Run from 06_enamine or its parent. Local outputs only.
root <- if (dir.exists("06_enamine/private")) "06_enamine" else "."
f <- list.files(file.path(root,"private"),"4T1.*[.]csv$",full.names=TRUE)
stopifnot(length(f)==1)
d <- read.csv(f,check.names=FALSE)
id <- c("Row","Column","WELL LABEL","Z","T","Plate ID")
stopifnot(all(id %in% names(d)), !anyDuplicated(names(d)),nrow(d)==52,
          !anyDuplicated(d[c("Row","Column")]),all(d$Column %in% 2:5),
          setequal(d$Row,strsplit("BCDEFGHIJLMNO","")[[1]]))
X <- as.matrix(d[,!names(d) %in% id])
ref <- d$Row=="B"
stopifnot(is.numeric(X),all(is.finite(X)),ncol(X)==238,sum(ref)==4)
v <- apply(X,2,var)
mu <- colMeans(X[ref,])
stopifnot(all(mu>0))
s <- apply(X[ref,],2,sd)
cv <- s/mu
eligible <- v>0 & cv>=0.001
R <- cor(X[,eligible],method="pearson")
stopifnot(all(is.finite(R)))
select <- function(ord) {
  k <- integer()
  for(j in ord) if(!any(abs(R[j,k])>0.95)) k <- c(k,j)
  colnames(R)[k]
}
idx <- seq_len(ncol(R))
kept <- select(idx)
revset <- select(rev(idx))
low <- select(order(colMeans(abs(R)),idx))
audit <- data.frame(feature=colnames(X),variance=v,control_mean=mu,control_sd=s,cv_pct=100*cv,
  decision=ifelse(v==0,"variance",ifelse(cv<0.001,"cv",ifelse(names(v)%in%kept,"keep","correlation"))),
  representative=NA_character_,r=NA_real_,reverse_keep=names(v)%in%revset,low_corr_keep=names(v)%in%low)
for(i in which(audit$decision=="correlation")){
  a <- R[i_name <- names(v)[i],kept]
  k <- which(abs(a)>0.95)[1]
  audit$representative[i] <- kept[k]
  audit$r[i] <- a[k]
  stopifnot(match(kept[k],names(v))<i)
}
pairs <- which(upper.tri(R)&abs(R)>0.95,arr.ind=TRUE)
edges <- data.frame(a=rownames(R)[pairs[,1]],b=colnames(R)[pairs[,2]],r=R[pairs])
out <- file.path(root,"step2_local")
dir.create(out,showWarnings=FALSE)
save_csv <- function(x,name) write.csv(x,file.path(out,name),row.names=FALSE,na="")
save_csv(audit,"audit.csv")
save_csv(edges,"pairs.csv")
save_csv(d[,c(id,kept)],"selected.csv")
print(table(audit$decision))
print(audit[audit$decision=="cv",c("cv_pct","control_sd")])
print(table(sub(".* ","",names(v)),audit$decision))
print(c(edges=nrow(edges),negative=sum(edges$r<0),max_remaining=max(abs(R[kept,kept][upper.tri(R[kept,kept])])),reverse=length(revset),shared_rev=length(intersect(kept,revset)),low=length(low),shared_low=length(intersect(kept,low)),popCV=sum(cv*sqrt(3/4)<0.001)))
print(table(sub(" .*","",names(v)),audit$decision))
print(head(sort(table(na.omit(audit$representative)),decreasing=TRUE)))
